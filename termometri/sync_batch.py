"""Stato del trasferimento sequenziale di uno o più termometri."""
from dataclasses import dataclass, field
from time import monotonic

from .protocol import Sample
from .sensor_store import Report


@dataclass
class HistoryBatch:
    sensors: tuple[Sample, ...]
    automatic: bool
    index: int = 0
    added: int = 0
    missing: int = 0
    conflicts: int = 0
    failures: dict[str, str] = field(default_factory=dict)

    @property
    def current(self):
        return self.sensors[self.index]

    @property
    def finished(self):
        return self.index == len(self.sensors)

    def skip_pending(self, address):
        """Conserva i trasferimenti conclusi e quello in corso."""
        cut = self.index + 1
        self.sensors = self.sensors[:cut] + tuple(
            s for s in self.sensors[cut:] if s.address != address
        )

    def progress(self, text):
        prefix = f"Storico {self.index+1}/{len(self.sensors)}  ·  " if self.automatic else ""
        return f"{prefix}{self.current.code}  ·  {text}"

    def record(self, report: Report | None, error: str, waiting=()):
        if report is None:
            self.failures[self.current.address] = error
            text = self.progress(error)
        else:
            self.added += report.new
            self.missing += report.missing
            self.conflicts += report.conflicts
            text = self.progress(f"Nuove misure {report.new} · Già presenti {report.repeated}")
        self.index += 1
        if self.automatic and self.finished:
            total = len(self.sensors)
            text = f"Storico aggiornato per {total-len(self.failures)}/{total} sensori · Nuove misure {self.added}"
            retry = self.failures.keys() - set(waiting)
            if retry:
                codes = ", ".join(s.code for s in self.sensors if s.address in retry)
                text += f" · Da riprovare {codes}"
        if self.finished and (self.missing or self.conflicts):
            text += f" · Mancanti {self.missing} · Discrepanze {self.conflicts}"
        return text

    def details(self):
        return "\n".join(f"{s.model} {s.code} — {self.failures[s.address]}"
                         for s in self.sensors if s.address in self.failures)


@dataclass
class PendingSensor:
    sensor: Sample
    failures: int
    retry_after: float
    ready: bool = False


class SignalRecovery:
    """Attende annunci reali. Un solo posto in coda per indirizzo Bluetooth."""
    def __init__(self):
        self.pending: dict[str, PendingSensor] = {}

    def on_return(self, sample, previous, batch, synced_sensors):
        """Un minuto intero senza diretta, anche se il PC dormiva tra due annunci."""
        if (previous is None or sample.model != previous.model
                or sample.at // 60 <= previous.at // 60 + 1
                or sample.address in self.pending):
            return
        if batch and any(s.address == sample.address for s in batch.sensors[batch.index:]):
            return
        if any(s.address == sample.address and s.model == sample.model for s in synced_sensors()):
            self.schedule(sample, ready=True)

    def schedule(self, sensor, *, ready):
        """La prima richiesta in coda non è un tentativo fallito."""
        self.pending.setdefault(sensor.address, PendingSensor(sensor, 0, 0, ready=ready))

    def unavailable(self, sensor, automatic):
        previous = self.pending.get(sensor.address)
        if not automatic and previous is None:
            return
        # Primo rientro immediato. Se il sensore trasmette ma GATT continua
        # a fallire, distanzia le connessioni senza interrogare la radio.
        failures = previous.failures + 1 if previous else 1
        delay = 0 if failures == 1 else min(60, 5 * 2**min(failures-2, 4))
        self.pending[sensor.address] = PendingSensor(sensor, failures, monotonic()+delay)

    def resolved(self, address):
        self.pending.pop(address, None)

    def observe(self, sample):
        item = self.pending.get(sample.address)
        if item and item.sensor.model == sample.model and monotonic() >= item.retry_after:
            item.sensor = sample
            item.ready = True

    def take_ready(self):
        for item in self.pending.values():
            if item.ready:
                item.ready = False
                return item.sensor
        return None

    def message(self):
        if not self.pending:
            return ""
        codes = ", ".join(item.sensor.code for item in self.pending.values())
        return f" · Recupero automatico al ritorno del segnale per {codes}"
