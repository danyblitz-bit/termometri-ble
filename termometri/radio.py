"""Acquisizione BLE. Nessun pairing, collegamento GATT o comando al sensore."""
import asyncio
from dataclasses import replace
import logging
from threading import Event, Thread
from time import monotonic, time

from bleak import BleakScanner
from .protocol import HISTORY_MODELS, packets


# Un pacchetto in coda conserva la sua ora, ma non prova che il sensore sia
# ancora raggiungibile. Lo stesso limite vale per il riuso del dispositivo.
FRESH_SECONDS = 10


def readings(device, adv, now):
    """Associa i dati all'evento radio che li contiene, anche dopo lo standby."""
    name = adv.local_name or device.name or ""
    platform = getattr(adv, "platform_data", None) or ()
    pair = platform[1] if len(platform) == 2 else None
    if not hasattr(pair, "adv") or not hasattr(pair, "scan"):
        # Gli altri backend possono fornire soltanto l'annuncio aggregato.
        yield from packets(name, device.address, adv.manufacturer_data, adv.rssi, now)
        return

    # Bleak accoppia l'ultimo annuncio e l'ultima risposta di scansione.
    # Il nome può provenire dall'altro evento. Orario, RSSI e dati no.
    candidates = []
    for event in (pair.adv, pair.scan):
        if event is None:
            continue
        fields = {
            m.company_id: bytes(m.data)
            for m in event.advertisement.manufacturer_data
            if m.company_id & 255 == 0xC2
        }
        if not fields:
            continue
        try:
            stamp = event.timestamp
            if stamp is None or stamp.tzinfo is None:
                continue
            at = int(stamp.timestamp())
        except (AttributeError, OSError, OverflowError, TypeError, ValueError):
            continue
        if at <= 0 or at > now + 2:
            continue
        values = packets(name, device.address, fields, event.raw_signal_strength_in_dbm, at)
        if values:
            candidates.append((stamp, values))
    if candidates:
        for value in max(candidates, key=lambda item: item[0])[1]:
            yield replace(value, radio_time=True)


def receive(device, adv):
    """Una ricerca GATT deve trovare un annuncio ancora attuale."""
    now = int(time())
    return next((s for s in readings(device, adv, now) if now - s.at <= FRESH_SECONDS), None)


class Receiver(Thread):
    def __init__(self, sample, status):
        super().__init__(name="Bluetooth", daemon=True)
        self.sample = sample
        self.status = status
        self.stopping = Event()
        self.restart = Event()
        self._recent = {}

    def recent_device(self, sample):
        """Riusa il rilevamento BLE per il rientro, se è ancora fresco."""
        entry = self._recent.get(sample.address)
        if entry:
            at, model, device = entry
            if model == sample.model and monotonic() - at <= FRESH_SECONDS:
                return device
        return None

    def on_packet(self, device, adv):
        now = int(time())
        for value in readings(device, adv, now):
            age = max(0, now - value.at)
            if value.model in HISTORY_MODELS and age <= FRESH_SECONDS:
                self._recent[value.address] = (monotonic() - age, value.model, device)
            self.sample(value)

    async def listen(self):
        while not self.stopping.is_set():
            self._recent.clear()
            self.restart.clear()
            self.status("Avvio Bluetooth…")
            try:
                async with BleakScanner(self.on_packet) as scanner:
                    self.status("In ascolto")
                    while not self.stopping.is_set() and not self.restart.is_set():
                        await asyncio.sleep(.5)
                        # Bleak 3.1 non segnala pubblicamente lo stop di WinRT
                        # quando si spegne la radio durante la scansione.
                        watcher = getattr(getattr(scanner, "_backend", None), "watcher", None)
                        if watcher is not None and watcher.status.name in ("ABORTED", "STOPPED"):
                            raise RuntimeError("Ricevitore BLE arrestato")
            except Exception:
                logging.exception("Scansione interrotta")
                self.status("Bluetooth non disponibile · nuovo tentativo tra 10 s")
                for _ in range(20):
                    if self.stopping.is_set() or self.restart.is_set():
                        break
                    await asyncio.sleep(.5)

    def run(self):
        asyncio.run(self.listen())

    def close(self):
        self.stopping.set()
        self.join(timeout=4)
