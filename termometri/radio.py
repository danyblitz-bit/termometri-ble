"""Acquisizione BLE. Nessun pairing, collegamento GATT o comando al sensore."""
import asyncio
import logging
from threading import Event, Thread
from time import monotonic, time

from bleak import BleakScanner
from .protocol import HISTORY_MODELS, decode, packets


def receive(device, adv):
    return decode(adv.local_name or device.name or "", device.address,
                  adv.manufacturer_data, adv.rssi, int(time()))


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
            if model == sample.model and monotonic() - at <= 10:
                return device
        return None

    def on_packet(self, device, adv):
        for value in packets(adv.local_name or device.name or "",device.address,
                             adv.manufacturer_data,adv.rssi,int(time())):
            if value.model in HISTORY_MODELS:
                self._recent[value.address] = (monotonic(), value.model, device)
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
