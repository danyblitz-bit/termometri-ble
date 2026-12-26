"""Decodifica degli annunci di temperatura e delle notifiche GATT."""

from dataclasses import dataclass, field, replace
import re
from struct import unpack_from
from typing import Mapping

HISTORY_MODELS = {"TP350S", "TP351S", "TP357S", "TP358S", "TP359S"}
WIFI_MODELS = {"TP361", "TP371", "TP371S", "TP3711"}
BOX_MODELS = {"TP391", "TP360", "TP393"}
LIVE_MODELS = (
    HISTORY_MODELS
    | WIFI_MODELS
    | BOX_MODELS
    | {"TP349", "TP350", "TP351", "TP357", "TP358", "TP359", "TP397", "TP59", "TP57"}
)
CLOCK_MODELS = {"TP350S", "TP351S"}
# Type 3 in the S family. Types 1, 2, 5 and 6 have no selectable buzzer.
BUZZER_MODELS = {"TP359S"}


@dataclass(frozen=True)
class Sample:
    address: str
    model: str
    at: int
    celsius: float
    humidity: int
    battery: int | None
    rssi: int | str  # dBm, oppure canale diretto senza misura di potenza

    # Metadato di transito. Nel registro l'istante di ricezione è già in at.
    radio_time: bool = field(default=False, compare=False, repr=False)

    @property
    def code(self):
        key, _, channel = self.address.partition("/")
        return key.replace(":", "")[-4:] + (" · " + channel if channel else "")


def decode(
    name: str, address: str, fields: Mapping[int, bytes], rssi: int, at: int
) -> Sample | None:
    match = re.fullmatch(r"(TP\d{2,4}S?)(?:\s*\([\da-fA-F]{4}\))?", name.strip().upper())
    if not match or match[1] not in LIVE_MODELS:
        return None
    # WinRT espone i primi due byte come ID del produttore. Il secondo
    # contiene invece la parte bassa della temperatura e cambia nel tempo.
    found = set()
    for company, tail in fields.items():
        if company & 0xFF != 0xC2 or not 0 <= company <= 65535:
            continue
        data = company.to_bytes(2, "little") + tail
        sizes = (7, 13) if match[1] in CLOCK_MODELS else (6, 7, 12, 13)
        if match[1] in BOX_MODELS | WIFI_MODELS:
            sizes = (6, 7, 8, 12, 13, 14)
        if len(data) not in sizes:
            continue
        tenths, humidity, flags = unpack_from("<hBB", data, 1)
        if not -500 <= tenths <= 700 or humidity > 100:
            continue
        battery = flags & (0x03 if match[1] not in CLOCK_MODELS and data[5] == 44 else 0x1F)
        found.add(
            Sample(
                address.upper(),
                match[1],
                at,
                tenths / 10,
                humidity,
                battery if battery < 3 else None,
                rssi,
            )
        )
    return found.pop() if len(found) == 1 else None


def packets(name, address, fields, rssi, at):
    """Il profilo centrale usa un indirizzo fisico con indice di canale separato."""
    model = name.strip().upper().split(" ")[0].split("(")[0]
    if model in BOX_MODELS:
        frames = [
            k.to_bytes(2, "little") + v
            for k, v in fields.items()
            if 0 <= k <= 65535 and k & 255 == 194 and len(v) >= 5 and v[3] & 7 == 1
        ]
        if len(frames) > 1:
            return ()
        if frames:
            frame = frames[0]
            if len(frame) not in (7, 8, 13, 14, 28):
                return ()
            results = {}
            for index in range(4 if len(frame) == 28 else 1):
                segment = frame[index * 7 : index * 7 + 7]
                tenths, humidity, flags = unpack_from("<hBB", segment, 1)
                channel = segment[6] & 15
                if humidity > 100 or not -500 <= tenths <= 700 or channel > 3:
                    continue
                if channel in results:
                    return ()
                battery = flags & 31
                ident = address.upper() + (f"/{channel}" if channel else "")
                results[channel] = Sample(
                    ident, model, at, tenths / 10, humidity, battery if battery < 3 else None, rssi
                )
            return tuple(results.values())
    item = decode(name, address, fields, rssi, at)
    return (item,) if item else ()


def notification(sample, raw, at):
    if len(raw) != 7 or raw[:3] != b"\xc2\x00\x00":
        return None
    tenths, hum = unpack_from("<hB", raw, 3)
    if not -500 <= tenths <= 700 or hum > 100:
        return None
    return replace(sample, at=int(at), celsius=tenths / 10, humidity=hum, rssi="GATT", radio_time=False)


def history_count(now, anchor, second):
    from .history import MAX_RECORDS

    if anchor is None:
        return MAX_RECORDS
    last = now // 60 * 60
    if second is not None and now % 60 < second:
        last -= 60
    return max(0, min(MAX_RECORDS, last // 60 - anchor // 60))


def heat_index(celsius, humidity):
    """Regressione di Rothfusz con la soglia adottata da TempPro Sensor."""
    f = round(celsius * 1.8 + 32, 1)
    h = humidity
    if f < 80:
        return celsius
    if f > 112 or not 0 <= h <= 100:
        return None
    result = (
        -42.379
        + 2.04901523 * f
        + 10.14333127 * h
        - 0.22475541 * f * h
        - 0.00683783 * f * f
        - 0.05481717 * h * h
        + 0.00122874 * f * f * h
        + 0.00085282 * f * h * h
        - 0.00000199 * f * f * h * h
    )
    return (round(result, 1) - 32) / 1.8


def comfort(humidity):
    return "Secco" if humidity < 40 else "Umido" if humidity > 60 else "Comfort"


def number(value, fahrenheit=False):
    if fahrenheit:
        value = value * 1.8 + 32
    return f"{value:.1f}".replace(".", ",")


def warnings(sample, limits):
    low, high, dry, wet = limits
    return [
        label
        for value, bound, is_low, label in (
            (sample.celsius, low, True, "Temperatura bassa"),
            (sample.celsius, high, False, "Temperatura alta"),
            (sample.humidity, dry, True, "Umidità bassa"),
            (sample.humidity, wet, False, "Umidità alta"),
        )
        if bound is not None and (value < bound if is_low else value > bound)
    ]
