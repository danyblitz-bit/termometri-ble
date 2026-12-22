"""Ingressi TempPro 4.6 in sola lettura. Non importa account o credenziali."""

from contextlib import closing
from dataclasses import dataclass
from datetime import datetime
import csv
from pathlib import Path
import re
import sqlite3
from struct import unpack_from
from .protocol import Sample, LIVE_MODELS
from .storage import events, put
from .qr import address


@dataclass(frozen=True)
class Reading:
    sample: Sample
    name: str = ""


def cloud_battery(percent):
    # MainActivity.T, campo buttery. Zero indica valore assente.
    if not 0 < percent <= 100:
        return None
    return 0 if percent <= 15 else 2 if percent >= 70 else 1


def decode_channels(temperature, humidity):
    """Comandi 73 e 75 della risposta originale. Abbina solo istanti identici."""

    def decode(records, size):
        out = {}
        for ints, payload in records:
            if len(ints) < 5 or ints[0] != 2 or len(payload) < size:
                continue
            stamp = int(ints[4])
            value = unpack_from("<h", payload)[0] / 10 if size == 2 else payload[0]
            if stamp in out and out[stamp] != value:
                raise ValueError("Valori discordanti nel canale.")
            out[stamp] = value
        return out

    t, h = decode(temperature, 2), decode(humidity, 1)
    for at in sorted(t.keys() & h.keys()):
        if -50 <= t[at] <= 70 and 0 <= h[at] <= 100:
            yield at, t[at], h[at]


def reading(mac, model, name, stamp, temp, hum, channel=0):
    raw = mac.strip().upper()
    key = address(raw)
    if raw not in (key, key.replace(":", "")) or not 0 <= channel <= 15:
        raise ValueError("Identificativo del sensore non valido.")
    if channel:
        key += f"/{channel}"
    if (
        model not in LIVE_MODELS
        or not 0 < stamp < 4102444800
        or not -50 <= temp <= 70
        or not 0 <= hum <= 100
    ):
        raise ValueError("Modello o misura non validi nel file TempPro.")
    return Reading(
        Sample(key, model, int(stamp), round(temp, 1), round(hum), None, "TempPro"), name[:30]
    )


def read_android(path):
    uri = Path(path).resolve().as_uri() + "?mode=ro&immutable=1"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA query_only=ON")
        tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not {"DeviceBean", "HumitureBean"} <= tables:
            raise ValueError("Archivio Android TempPro non riconosciuto.")
        sql = """SELECT d.mac,d.name,d.alias,h.timeInMillis,h.temperature,h.humidity,h.boxSonIndex
               FROM HumitureBean h JOIN DeviceBean d ON d.mac=h.mac AND d.boxSonIndex=h.boxSonIndex
               WHERE h.timeType=0 AND h.isValid=1 ORDER BY h.timeInMillis"""
        for mac, name, alias, at, temp, hum, ch in db.execute(sql):
            if hum == 255:
                continue
            model = name.upper().split(" ")[0].split("(")[0]
            if model == "TP3711":
                model = "TP371S"
            yield reading(mac, model, alias or "", at // 1000, temp, hum, ch)


def parse_date(date, clock, order):
    value = date.strip().replace(".", "/").replace("-", "/") + " " + clock.strip()
    for day in ("%Y/%m/%d", "%m/%d/%Y" if order == "mdy" else "%d/%m/%Y"):
        for fmt in ("%H:%M:%S", "%H:%M", "%I:%M:%S %p", "%I:%M %p"):
            try:
                return int(datetime.strptime(value, day + " " + fmt).timestamp())
            except ValueError:
                pass
    raise ValueError(f"Data non leggibile nel CSV · {value[:40]}")


def read_csv(text, mac, model, name="", order="dmy", channel=0):
    lines = text.replace("\ufeff", "").splitlines()
    for idx, line in enumerate(lines[:5]):
        sep = ";" if line.count(";") >= 3 else ","
        cols = next(csv.reader([line], delimiter=sep))
        if len(cols) >= 4 and any(
            x in cols[2].lower() for x in ("temp", "celsius", "fahrenheit", "°", "℃", "℉")
        ):
            fahr = bool(re.search("fahrenheit|° *f|℉|_f\\b", cols[2], re.I))
            break
    else:
        raise ValueError("Il CSV non contiene le quattro colonne TempPro.")
    for i, parts in enumerate(csv.reader(lines[idx + 1 :], delimiter=sep), idx + 2):
        if not parts or not any(parts):
            continue
        if len(parts) < 4:
            raise ValueError(f"Riga incompleta · {i}")
        d, clock, temperature, humidity = map(str.strip, parts[:4])
        if temperature == "-" or humidity == "-":
            continue
        temp = float(temperature.replace(",", "."))
        if fahr:
            temp = (temp - 32) / 1.8
        yield reading(
            mac,
            model,
            name,
            parse_date(d, clock, order),
            temp,
            float(humidity.rstrip("%")),
            channel,
        )


def read_wifi_zip(path, mac, model, name="", channel=0):
    """Archivi Wi-Fi TempPro, righe con payload Base64 e tempo in millisecondi."""
    from base64 import b64decode
    from zipfile import ZipFile

    fields = {"73": [], "75": []}
    with ZipFile(path) as archive:
        for entry in archive.infolist():
            if entry.is_dir() or not entry.filename.lower().endswith(".csv"):
                continue
            if entry.flag_bits & 1:
                raise ValueError("Occorre un archivio esportato in chiaro.")
            with archive.open(entry) as stream:
                for raw in stream:
                    parts = raw.decode("utf-8-sig").strip().split("|")
                    if len(parts) < 7 or parts[1] not in fields or parts[2][1:2] != "2":
                        continue
                    timestamp = int(parts[6])
                    fields[parts[1]].append(
                        ([2, 0, 0, 0, timestamp], b64decode(parts[5], validate=True))
                    )
    for stamp, t, h in decode_channels(fields["73"], fields["75"]):
        yield reading(mac, model, name, stamp // 1000, t, h, channel)


def store_readings(archive, records):
    """Inserisce in una transazione senza spostare il cursore BLE o generare allarmi."""
    db = archive.db
    latest = {}
    inserted = 0
    with db:
        db.execute("BEGIN IMMEDIATE")
        for record in records:
            s = record.sample
            key = s.address
            if key not in latest:
                row = db.execute("SELECT model FROM devices WHERE address=?", (key,)).fetchone()
                if row and row[0] != s.model:
                    raise ValueError("Il modello non coincide con quello già registrato.")
                db.execute("INSERT OR IGNORE INTO devices VALUES (?,?)", (key, s.model))
                if record.name:
                    db.execute(
                        "INSERT OR IGNORE INTO preferences(address,alias) VALUES (?,?)",
                        (key, record.name),
                    )
            prev = latest.get(key)
            if prev and prev.model != s.model:
                raise ValueError("Modelli in conflitto per lo stesso indirizzo.")
            if not prev or s.at >= prev.at:
                latest[key] = s
            row = db.execute(
                "SELECT at,celsius,humidity,battery,rssi,changes FROM measurements WHERE address=? AND minute=?",
                (key, s.at // 60 * 60),
            ).fetchone()
            if row and any(p[:3] == (s.at, s.celsius, s.humidity) for p in events(row)):
                continue
            inserted += int(put(db, key, s.at, s.celsius, s.humidity, None, s.rssi))
    for key, s in latest.items():
        if key not in archive.last or archive.last[key].at < s.at:
            archive.last[key] = s
    archive.refresh_views()
    return inserted
