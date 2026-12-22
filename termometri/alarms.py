"""Protocollo GATT delle soglie locali per le famiglie S verificate."""

from dataclasses import dataclass
import asyncio
from math import isfinite
from struct import pack, unpack
from .history import BadFrame

READ = bytes.fromhex("cccc04000000046666")


@dataclass(frozen=True)
class Limits:
    low: float
    high: float
    dry: int
    wet: int
    temp_on: bool
    hum_on: bool


def validate(limits):
    if not (
        isfinite(limits.low)
        and isfinite(limits.high)
        and -20 <= limits.low < limits.high <= 60
        and 0 <= limits.dry < limits.wet <= 100
    ):
        raise BadFrame("Controlla minimi e massimi. Limiti ammessi da −20 a 60 °C e da 0 a 100%.")
    if round(limits.low * 100) >= round(limits.high * 100):
        raise BadFrame("Soglie troppo vicine.")
    if not all(isinstance(x, int) for x in (limits.dry, limits.wet)):
        raise BadFrame("Usa percentuali intere.")


def encode(limits):
    validate(limits)
    body = bytes([3, 8, 0, 0]) + pack(
        "<hhBBBB",
        round(limits.low * 100),
        round(limits.high * 100),
        int(limits.temp_on),
        limits.dry,
        limits.wet,
        int(limits.hum_on),
    )
    return b"\xcc\xcc" + body + bytes([sum(body) & 255]) + b"ff"


def decode(frame):
    if (
        len(frame) != 17
        or frame[:6] != bytes.fromhex("cccc04080000")
        or frame[-2:] != b"ff"
        or sum(frame[2:-3]) & 255 != frame[-3]
    ):
        raise BadFrame("Risposta delle soglie non riconosciuta.")
    low, high, a, dry, wet, b = unpack("<hhBBBB", frame[6:-3])
    if a not in (0, 1) or b not in (0, 1):
        raise BadFrame("Il dispositivo non indica uno stato degli avvisi utilizzabile.")
    limits = Limits(low / 100, high / 100, dry, wet, bool(a), bool(b))
    validate(limits)
    return limits


async def apply(read, write, *, expected, desired):
    """Mai inviare soglie senza lettura recente, poi verificare sul dispositivo."""
    if expected is None or await read() != expected:
        raise BadFrame("Le soglie sono cambiate. Rileggile prima di salvare.")
    await write(encode(desired))
    await asyncio.sleep(0.35)
    if await read() != desired:
        raise BadFrame("La rilettura non conferma le nuove soglie. Verifica il termometro.")
    return desired
