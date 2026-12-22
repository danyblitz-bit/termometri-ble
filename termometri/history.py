"""Protocollo storico TP350S/TP351S. Nessuna operazione di impostazione."""
from dataclasses import dataclass
from datetime import datetime
import struct

MAX_RECORDS = 28_800  # Richiesta iniziale di TempPro Sensor 4.6 per i modelli S
HEADER = b"\xcc\xcc\x01"
RECORD = struct.Struct("<hB")


class BadFrame(ValueError):
    pass


def request(at: int, count: int = MAX_RECORDS) -> bytes:
    if not 1 <= count <= MAX_RECORDS:
        raise ValueError("Numero di campioni fuori intervallo")
    local = datetime.fromtimestamp(at)
    body = bytes([1, 9, 0, 0, 0, local.year - 2000, local.month, local.day,
                  local.hour, local.minute, local.second]) + count.to_bytes(2, "little")
    return b"\xcc\xcc" + body + bytes([sum(body) & 255, 0x66, 0x66])


def expected_size(data) -> int:
    if len(data) < 7 or data[:3] != HEADER or data[6] != 0:
        raise BadFrame("Intestazione dello storico non valida")
    length = int.from_bytes(data[3:6], "little")
    if length < 1 or length > 1 + MAX_RECORDS * RECORD.size or (length-1) % RECORD.size:
        raise BadFrame("Lunghezza dello storico non valida")
    return length + 9


@dataclass(frozen=True)
class Snapshot:
    address: str
    requested_at: int
    frame: bytes

    def __post_init__(self):
        if not isinstance(self.frame, bytes) or expected_size(self.frame) != len(self.frame):
            raise BadFrame("Trasferimento incompleto o dati in eccesso")
        if self.frame[-2:] != b"\x66\x66" or self.frame[-3] != sum(self.frame[2:-3]) & 255:
            raise BadFrame("Controllo di integrità dello storico fallito")

    @property
    def count(self):
        return (len(self.frame) - 10) // RECORD.size

    def records(self):
        # L'ordine dal più recente al più vecchio comprende anche minuti mancanti.
        return RECORD.iter_unpack(self.frame[7:-3])


def advance(older: Snapshot, newer: Snapshot) -> bool:
    """Un record nuovo in testa, ogni altro record spostato di una posizione."""
    if older.address!=newer.address or older.count!=newer.count or older.count<2:
        return False
    a,b=older.frame[7:-3],newer.frame[7:-3]
    return a!=b and a[:-RECORD.size]==b[RECORD.size:]


class Transfer:
    def __init__(self):
        self.data = bytearray()
        self.expected = None

    def push(self, msg: bytes) -> bool:
        if not self.data and not HEADER.startswith(msg[:3]):
            return False  # es. misura istantanea C2 prima dell'inizio della risposta
        self.data.extend(msg)
        if self.expected is None and len(self.data) >= 7:
            self.expected = expected_size(self.data)
        if self.expected is None:
            return False
        if len(self.data) > self.expected:
            raise BadFrame("Dati oltre il termine dello storico")
        return len(self.data) == self.expected
