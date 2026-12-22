"""Controllo asincrono delle release GitHub e consenso prima del download."""

import logging
from pathlib import Path
import sys
from threading import Event, Thread

from PySide6.QtCore import QObject, QTimer, QUrl, Signal, Qt
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QApplication, QMessageBox, QProgressDialog

from . import updates, update_install as install
from .version import VERSION
from .language import t


class UpdateController(QObject):
    finished = Signal(str, object, object)
    progress = Signal(int)

    def __init__(self, window, *, automatic=True):
        super().__init__(window)
        self.window = window
        self.cancel = Event()
        self.stopped = False
        self.manual = False
        self.pending = None
        self.offer = None
        self.dialog = None
        self.phase = "idle"
        menu = window.tools.menu()
        self.action = menu.addAction(t("Cerca aggiornamenti…"), lambda: self.check(manual=True))
        self.action.setProperty("uiText", "Cerca aggiornamenti…")
        self.finished.connect(self.complete)
        self.progress.connect(self.show_progress)
        self.timer = QTimer(self)
        self.timer.setInterval(500)
        self.timer.timeout.connect(self.resume)
        self.startup = QTimer(self)
        self.startup.setSingleShot(True)
        self.startup.timeout.connect(self.check)
        if automatic:
            self.startup.start(1800)

    def work(self, phase, fn):
        self.phase = phase
        self.action.setEnabled(False)

        def run():
            result = error = None
            try:
                result = fn()
            except Exception as exc:
                error = exc
            if self.stopped:
                if phase == "download" and result:
                    result.cleanup()
                return
            self.finished.emit(phase, result, error)

        Thread(target=run, name="Aggiornamento Termometri", daemon=True).start()

    def check(self, manual=False):
        if self.stopped or self.phase != "idle":
            return
        self.startup.stop()
        self.manual = manual
        self.work("check", updates.latest)

    def idle(self):
        self.phase = "idle"
        self.timer.stop()
        self.action.setEnabled(True)
        if self.dialog:
            self.dialog.hide()
            self.dialog.deleteLater()
            self.dialog = None

    def complete(self, phase, result, error):
        if self.stopped:
            if phase == "download" and result:
                result.cleanup()
            return
        if error is not None:
            self.idle()
            if isinstance(error, InterruptedError) and self.cancel.is_set():
                return
            if phase == "check" and not self.manual:
                logging.info("Controllo aggiornamenti non disponibile (%s)", type(error).__name__)
                return
            if isinstance(error, PermissionError):
                reason = (
                    "Cartella non scrivibile. Sposta l’EXE in una cartella personale e riprova."
                )
            elif isinstance(error, ValueError):
                reason = "Controllo di autenticità o avvio non riuscito. La versione installata è rimasta invariata."
            else:
                reason = "Impossibile completare l’aggiornamento. Controlla la rete e lo spazio disponibile."
            QMessageBox.warning(self.window, "Aggiornamento", reason)
            return
        if phase == "check":
            if result is None:
                self.idle()
                if self.manual:
                    QMessageBox.information(
                        self.window,
                        "Aggiornamenti",
                        f"Termometri BLE {VERSION} · Nessuna versione più recente.",
                    )
                return
            self.offer = result
        else:
            if self.cancel.is_set():
                result.cleanup()
                self.idle()
                return
            self.pending = result
            self.phase = "ready"
        self.timer.start()
        self.resume()

    def ask(self, release):
        if not getattr(sys, "frozen", False):
            choice = QMessageBox.question(
                self.window,
                "Nuova versione",
                f"È disponibile Termometri BLE {release.version}. Stai usando i sorgenti. Aprire la release per Windows?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if choice == QMessageBox.Yes:
                QDesktopServices.openUrl(QUrl(f"{updates.WEB}/tag/v{release.version}"))
            return False
        box = QMessageBox(self.window)
        box.setWindowTitle("Aggiorna Termometri BLE")
        box.setIcon(QMessageBox.Information)
        box.setTextFormat(Qt.PlainText)
        box.setText(
            f"Vuoi aggiornare Termometri BLE dalla versione {VERSION} alla {release.version}?"
        )
        box.setInformativeText(
            f"Download da GitHub · {release.size / 1e6:.1f} MB\n"
            "L’app verificherà la firma del progetto e proverà la nuova versione prima del riavvio. "
            "Il registro e le preferenze resteranno sul PC."
        )
        confirm = box.addButton("Aggiorna e riavvia", QMessageBox.AcceptRole)
        later = box.addButton("Più tardi", QMessageBox.RejectRole)
        box.setDefaultButton(later)
        box.setEscapeButton(later)
        box.exec()
        return box.clickedButton() == confirm

    def resume(self):
        if self.stopped:
            return
        if QApplication.activeModalWidget() or self.window.name.editing:
            return
        if self.offer:
            release, self.offer = self.offer, None
            self.timer.stop()
            if not self.ask(release):
                self.idle()
                return
            self.cancel.clear()
            self.dialog = QProgressDialog("Scaricamento da GitHub…", "Annulla", 0, 100, self.window)
            self.dialog.setWindowTitle("Aggiornamento")
            self.dialog.setWindowModality(Qt.NonModal)
            self.dialog.setAutoClose(False)
            self.dialog.setAutoReset(False)
            self.dialog.canceled.connect(self.cancel.set)
            self.dialog.show()
            self.work(
                "download",
                lambda: install.prepare(
                    Path(sys.executable), release, self.cancel, self.progress.emit
                ),
            )
        elif self.pending:
            if self.cancel.is_set():
                self.pending.cleanup()
                self.pending = None
                self.idle()
                return
            if self.window.batch or self.window.device_busy:
                self.dialog.setLabelText("Attendo la fine della comunicazione Bluetooth…")
                return
            self.timer.stop()
            task, self.pending = self.pending, None
            try:
                install.handoff(task)
            except OSError:
                task.cleanup()
                self.idle()
                QMessageBox.warning(
                    self.window,
                    "Aggiornamento",
                    "Impossibile riavviare l’app. Nessuna modifica applicata.",
                )
                return
            self.idle()
            self.window.close()

    def show_progress(self, value):
        if not self.dialog or self.cancel.is_set():
            return
        if value < 0:
            self.dialog.setRange(0, 0)
            self.dialog.setLabelText("Verifica della nuova versione…")
        else:
            self.dialog.setValue(value)

    def stop(self):
        self.stopped = True
        self.cancel.set()
        self.startup.stop()
        self.timer.stop()
        if self.pending:
            self.pending.cleanup()
            self.pending = None
        if self.dialog:
            self.dialog.hide()


def attach(window):
    returning = (
        len(sys.argv) == 3
        and sys.argv[1] in ("--updated", "--restored")
        and getattr(sys, "frozen", False)
    )
    controller = UpdateController(window, automatic=not returning)
    window.updates = controller
    if not returning:
        return

    def ready():
        try:
            task = install.acknowledge(Path(sys.executable), sys.argv[2])
        except (ValueError, OSError):
            logging.warning("Impossibile confermare il riavvio dell’aggiornamento")
            return
        if task:
            # PySide conserva un riferimento debole ai metodi associati.
            # Il callback conserva l'operazione finché il processo di sostituzione è uscito.
            QTimer.singleShot(10000, lambda current=task: current.cleanup())
            if sys.argv[1] == "--restored":
                QMessageBox.warning(
                    window,
                    "Aggiornamento",
                    "Avvio non riuscito. Ho ripristinato la versione precedente.",
                )
            else:
                window.footer.setText(f"Aggiornamento completato · Termometri BLE {VERSION}")

    QTimer.singleShot(800, ready)
