"""Richieste di invio dell’ora, persistenti e legate a indirizzo e modello."""

from time import monotonic, time
from PySide6.QtCore import QObject, QSettings, Signal
from PySide6.QtWidgets import QApplication
from .clock_sync import WaitForWindows, Outcome
from .protocol import CLOCK_MODELS
from .sync import Download, SensorUnavailable


def group(sample):
    return "clocks/" + sample.address.replace(":", "") + "-" + sample.model + "/"


def enqueue(config, sample):
    if sample.model not in CLOCK_MODELS:
        raise ValueError("Orologio non supportato.")
    config.setValue(group(sample) + "state", "pending")
    config.setValue(group(sample) + "note", "In attesa di Windows e del segnale")
    config.sync()


def reserve(filename, key):
    # Il worker apre la propria istanza. Se si spegne il PC dopo questo punto,
    # non si può dimostrare la mancata trasmissione e non si deve duplicarla.
    config = QSettings(filename, QSettings.IniFormat)
    if config.value(key + "state") != "pending":
        raise ValueError("Richiesta non più attiva.")
    config.setValue(key + "state", "sending")
    config.setValue(key + "attempted", str(int(time())))
    config.setValue(key + "note", "Invio avviato, esito non confermato")
    config.sync()
    if config.status() != QSettings.NoError:
        raise ValueError("Impossibile salvare lo stato della richiesta.")


class ClockQueue(QObject):
    finished = Signal(object, object)
    progress = Signal(str)

    def __init__(self, parent):
        super().__init__(parent)
        self.window = parent
        self.config = parent.config
        self.worker = self.current = None
        self.retry_at = 0
        self.retry_device = {}
        self.finished.connect(self.complete)
        self.progress.connect(parent.clock_info.setText)
        self.display()

    def pending(self, sample):
        return self.config.value(group(sample) + "state") == "pending"

    def status(self, sample):
        return self.config.value(group(sample) + "note", "")

    def last_attempt(self, sample):
        return int(self.config.value(group(sample) + "attempted", "0"))

    def request(self, sample):
        enqueue(self.config, sample)
        self.retry_at = 0
        self.retry_device.pop(sample.address, None)
        self.display()

    def finish(self, sample, state, note):
        self.config.setValue(group(sample) + "state", state)
        self.config.setValue(group(sample) + "note", note)
        self.config.sync()
        self.display()

    def cancel(self, sample):
        self.finish(sample, "cancelled", "Invio annullato")

    def display(self, reason=""):
        w = self.window
        names = [
            w.archive.settings(s.address).alias or s.code
            for s in w.samples.values()
            if self.pending(s)
        ]
        text = "Ora in attesa · " + ", ".join(names) if names else ""
        if text and reason:
            text += "\n" + reason
        w.clock_info.setText(text)
        w.clock_info.setVisible(bool(text))

    def tick(self):
        w = self.window
        if (
            w.closing
            or self.worker
            or w.batch
            or w.device_busy
            or QApplication.activeModalWidget()
            or monotonic() < self.retry_at
        ):
            return
        for key, sample in w.samples.items():
            if (
                sample.model not in CLOCK_MODELS
                or not self.pending(sample)
                or monotonic() < self.retry_device.get(key, 0)
                or not w.is_current(key, int(time()))
            ):
                continue
            self.current = sample
            w.device_busy = True
            w.update_tools()
            filename = self.config.fileName()
            prefix = group(sample)
            self.worker = Download(
                sample,
                self.progress.emit,
                self.finished.emit,
                clock=True,
                on_live=w.packet.emit,
                before_send=lambda: reserve(filename, prefix),
            )
            try:
                self.worker.start()
            except RuntimeError as exc:
                self.complete(None, str(exc))
            return

    def complete(self, result, error):
        w = self.window
        if w.closing or not self.worker:
            return
        sample = self.current
        self.worker = self.current = None
        self.config.sync()
        w.device_busy = False
        w.update_tools()
        if isinstance(error, WaitForWindows):
            self.retry_at = monotonic() + 60
            self.display(str(error))
        elif isinstance(error, SensorUnavailable) and self.pending(sample):
            self.retry_device[sample.address] = monotonic() + 120
            self.display(f"{sample.code} · Attendo il segnale")
        else:
            if isinstance(result, Outcome):
                info = "risposta ricevuta" if result.reply else "senza conferma"
                text = f"Ora inviata il {result.wall:%d/%m/%Y alle %H:%M:%S} · {info}"
                if result.limits:
                    text += " · " + result.limits
                self.finish(sample, "done" if result.reply else "unconfirmed", text)
            else:
                text = "Invio non confermato · " + str(error)
                self.finish(sample, "error", text)
            w.footer.setText(f"{sample.code} · {text}")
        w.recover_if_ready()

    def close(self):
        if self.worker:
            self.worker.close()
            self.worker = None
