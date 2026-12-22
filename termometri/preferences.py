from math import isfinite

from PySide6.QtCore import Signal, Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QApplication,
    QCheckBox,
    QPushButton,
    QHBoxLayout,
    QGridLayout,
    QMessageBox,
    QSystemTrayIcon,
    QLineEdit,
    QVBoxLayout,
)
from .widgets import label, TEAL, MUTED
from .protocol import CLOCK_MODELS, BUZZER_MODELS, number
from .sync import Download
from .alarms import Limits, validate
from .archive import Settings


def parse_limits(fields):
    result = []
    for i, text in enumerate(fields):
        if not text.strip():
            result.append(None)
            continue
        try:
            val = float(text.replace(",", "."))
        except ValueError:
            raise ValueError("Inserisci un numero o lascia vuoto il campo.") from None
        if not isfinite(val) or (i < 2 and not -50 <= val <= 70):
            raise ValueError("La temperatura deve essere tra −50 e 70 °C.")
        if i >= 2 and (not val.is_integer() or not 0 <= val <= 100):
            raise ValueError("L’umidità deve essere un numero intero tra 0 e 100.")
        result.append(val if i < 2 else int(val))
    for lo, hi in (result[:2], result[2:]):
        if lo is not None and hi is not None and lo >= hi:
            raise ValueError("Il minimo deve essere inferiore al massimo.")
    return tuple(result)


class Preferences(QDialog):
    progress = Signal(str)
    finished_job = Signal(object, object)

    def __init__(self, parent, sample, settings):
        super().__init__(parent)
        self.sample = sample
        self.job = self.previous = None
        self.clock_change = False
        self.fahr = parent.unit.isChecked()
        self.setWindowTitle("Nome e avvisi")
        self.setMinimumWidth(505)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(21, 17, 21, 17)
        outer.setSpacing(10)
        outer.addWidget(label(f"{sample.model}  ·  {sample.code}", 19, TEAL, True))
        mac = label(sample.address, 13, MUTED)
        mac.setTextInteractionFlags(Qt.TextSelectableByMouse)
        outer.addWidget(mac)
        form = QFormLayout()
        self.alias = QLineEdit(settings.alias)
        self.alias.setPlaceholderText("Es. Soggiorno")
        self.alias.setMaxLength(30)
        form.addRow("&Nome", self.alias)
        outer.addLayout(form)
        self.app_enabled = QCheckBox("Avvisi dell’app per temperatura e umidità")
        self.app_enabled.setChecked(settings.app_enabled)
        outer.addWidget(self.app_enabled)
        grid = QGridLayout()
        grid.addWidget(label("Minimo", 13, MUTED), 0, 1)
        grid.addWidget(label("Massimo", 13, MUTED), 0, 2)
        self.fields = []
        self.original = settings.limits
        self.original_text = []
        for i, name in enumerate(
            ("Temperatura (" + ("°F" if self.fahr else "°C") + ")", "Umidità (%)")
        ):
            grid.addWidget(label(name), i + 1, 0)
            for j, caption in enumerate(("minimo", "massimo")):
                entry = QLineEdit()
                entry.setAccessibleName(name + " " + caption)
                entry.setPlaceholderText("Nessuna soglia")
                v = settings.limits[2 * i + j]
                if v is not None:
                    entry.setText(self.display(v, i == 0))
                self.original_text.append(entry.text())
                self.fields.append(entry)
                grid.addWidget(entry, i + 1, j + 1)
        outer.addLayout(grid)
        self.device_enabled = QCheckBox("Cicalino del termometro")
        self.device_enabled.setEnabled(False)
        outer.addWidget(self.device_enabled)
        self.info = label("", 13, MUTED)
        self.info.setWordWrap(True)
        outer.addWidget(self.info)
        if sample.model in BUZZER_MODELS:
            row = QHBoxLayout()
            self.read = QPushButton("Leggi dal sensore")
            self.read.clicked.connect(lambda: self.start({}))
            self.apply = QPushButton("Applica al sensore…")
            self.apply.clicked.connect(self.write)
            self.apply.setEnabled(False)
            self.read.setEnabled(parent.batch is None and not parent.device_busy)
            row.addWidget(self.read)
            row.addWidget(self.apply)
            outer.addLayout(row)
            self.info.setText(
                "La lettura importa le soglie nei campi. Salva per usarle anche sul PC."
            )
        else:
            self.info.setText(
                "Cicalino non disponibile per questo modello. Gli avvisi funzionano sul PC."
            )
        self.low_battery = QCheckBox("Avvisa se la batteria è scarica")
        self.low_battery.setChecked(settings.low_battery)
        self.disconnected = QCheckBox("Avvisa dopo 3 minuti senza segnale")
        self.disconnected.setChecked(settings.disconnected)
        self.sound = QCheckBox("Suono di avviso")
        self.sound.setChecked(settings.sound)
        outer.addWidget(self.low_battery)
        outer.addWidget(self.disconnected)
        row = QHBoxLayout()
        row.addWidget(self.sound)
        self.preview = QPushButton("Prova avviso batteria")
        self.preview.clicked.connect(self.preview_battery)
        row.addWidget(self.preview)
        outer.addLayout(row)
        if sample.model in CLOCK_MODELS:
            self.pending = parent.clocks.pending(sample)
            self.clock = QCheckBox(
                "Annulla invio dell’ora in attesa"
                if self.pending
                else "Invia l’ora di Windows al salvataggio"
            )
            outer.addWidget(self.clock)
            status = parent.clocks.status(sample)
            if status:
                note = label(status, 13, MUTED)
                note.setWordWrap(True)
                outer.addWidget(note)
        self.error = label("")
        self.error.setObjectName("warning")
        self.error.setWordWrap(True)
        self.error.hide()
        outer.addWidget(self.error)
        self.buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        self.buttons.button(QDialogButtonBox.Save).setText("Salva")
        self.buttons.button(QDialogButtonBox.Cancel).setText("Annulla")
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        outer.addWidget(self.buttons)
        self.progress.connect(self.info.setText)
        self.finished_job.connect(self.completed)
        for button in self.findChildren(QPushButton):
            button.setAutoDefault(False)

    def display(self, value, temperature):
        if temperature and self.fahr:
            return number(value, True)
        return f"{value:g}".replace(".", ",")

    def limits(self):
        fields = [entry.text().strip() for entry in self.fields]
        if self.fahr:
            for i in range(2):
                if fields[i]:
                    if fields[i] == self.original_text[i]:
                        fields[i] = str(self.original[i])
                    else:
                        try:
                            fields[i] = str(
                                round((float(fields[i].replace(",", ".")) - 32) / 1.8, 4)
                            )
                        except ValueError:
                            raise ValueError("Temperatura non valida.") from None
        return parse_limits(fields)

    def preview_battery(self):
        title = self.alias.text().strip() or self.sample.model + " · " + self.sample.code
        self.parent().tray.showMessage(title, "Prova · Batteria scarica", QSystemTrayIcon.Warning)
        if self.sound.isChecked():
            QApplication.beep()
        self.info.setText(
            "Prova · Batteria scarica. Controlla le notifiche di Windows. La prova non cambia il registro."
        )

    def start(self, params):
        parent = self.parent()
        if self.job or parent.batch or parent.device_busy:
            self.info.setText("Trasferimento in corso. Riprova alla fine dello storico.")
            return
        parent.device_busy = True
        parent.update_tools()
        self.read.setEnabled(False)
        self.apply.setEnabled(False)
        self.buttons.button(QDialogButtonBox.Save).setEnabled(False)
        self.job = Download(
            self.sample,
            self.progress.emit,
            self.finished_job.emit,
            on_live=parent.packet.emit,
            limits=params,
        )
        self.job.start()

    def completed(self, result, error):
        self.release()
        self.previous = result if not error else None
        self.read.setEnabled(True)
        self.buttons.button(QDialogButtonBox.Save).setEnabled(True)
        self.device_enabled.setEnabled(self.previous is not None)
        self.apply.setEnabled(self.previous is not None)
        if error:
            self.info.setText(str(error))
            return
        for i, v in enumerate((result.low, result.high, result.dry, result.wet)):
            self.fields[i].setText(self.display(v, i < 2))
        self.device_enabled.setChecked(result.temp_on or result.hum_on)
        self.info.setText("Soglie ricevute e verificate sul dispositivo.")

    def write(self):
        if self.previous is None:
            return
        try:
            values = self.limits()
            if None in values:
                raise ValueError("Per il cicalino imposta tutte e quattro le soglie.")
            enabled = self.device_enabled.isChecked()
            desired = Limits(*values, enabled, enabled)
            validate(desired)
        except ValueError as exc:
            self.info.setText(str(exc))
            return
        if desired == self.previous:
            return
        if (
            QMessageBox.question(
                self,
                "Conferma",
                f"Applicare le soglie al termometro {self.sample.code}?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            == QMessageBox.Yes
        ):
            self.start(dict(desired=desired, expected=self.previous))

    def release(self):
        if self.job:
            self.job = None
            self.parent().device_busy = False
            self.parent().update_tools()
            self.parent().recover_if_ready()

    def done(self, result):
        if self.job:
            self.job.close()
            self.release()
        super().done(result)

    def accept(self):
        try:
            self.value = Settings(
                self.alias.text().strip(),
                self.limits(),
                self.app_enabled.isChecked(),
                self.low_battery.isChecked(),
                self.disconnected.isChecked(),
                self.sound.isChecked(),
            )
            self.clock_change = hasattr(self, "clock") and self.clock.isChecked()
        except ValueError as exc:
            self.error.setText(str(exc))
            self.error.show()
            return
        super().accept()
