"""Esportazione in background. L’utente sceglie i registri e conferma ogni invio."""

from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import tempfile
from threading import Thread
from PySide6.QtCore import QDate, Signal, Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDialog,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)
from . import sharing
from .archive import Archive
from .widgets import label, MUTED, TEAL
from .language import t, locale


def deliver(db, options, path, mail):
    # Una sola vista consistente anche quando l’app continua a registrare.
    directory = Path(path).parent if path else None
    with tempfile.TemporaryDirectory(dir=directory) as folder:
        root = Path(folder)
        files = []
        if not options.keys or options.step not in sharing.STEPS or options.start > options.end:
            raise ValueError("Selezione o intervallo non validi.")
        with closing(Archive(db)) as archive:
            archive.db.execute("BEGIN")
            count = 0
            if options.temppro:
                for index, key in enumerate(options.keys, 1):
                    code = archive.last[key].code.replace(" · ", "-")
                    target = root / f"TempPro-{index}-{code}.csv"
                    n = sharing.sensor_csv(archive, key, options, target)
                    count += n
                    files.append(target)
            else:
                files = [root / "Termometri.csv"]
                count = sharing.export(archive, options, files[0])
        if not count:
            raise ValueError("Il periodo selezionato non contiene misure.")
        if path:
            if len(files) == 1:
                output = files[0]
            else:
                output = root / "TempPro.zip"
                with ZipFile(output, "w", compression=ZIP_DEFLATED) as z:
                    for part in files:
                        z.write(part, part.name)
            output.replace(path)
        else:
            sender, to, *server = mail
            msg = sharing.message(sender, to, None, [(p.name, p.read_bytes()) for p in files])
            sharing.send(msg, *server)
        return count


class ExportDialog(QDialog):
    result_ready = Signal(str)

    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Esporta registri")
        self.setMinimumWidth(495)
        self.running = False
        layout = QVBoxLayout(self)
        layout.addWidget(label("Registri da includere", 16, TEAL, True))
        self.all_sensors = QCheckBox("Tutti i termometri")
        layout.addWidget(self.all_sensors)
        self.sensors = QListWidget()
        self.sensors.setMaximumHeight(110)
        for key, sample in parent.samples.items():
            name = parent.preferences[key].alias or sample.model
            row = QListWidgetItem(f"{name} · {sample.code}", self.sensors)
            row.setData(Qt.UserRole, key)
            row.setCheckState(Qt.Checked if key == parent.selected else Qt.Unchecked)
        self.all_sensors.clicked.connect(self.toggle)
        self.sensors.itemChanged.connect(self.update_all)
        self.update_all()
        layout.addWidget(self.sensors)
        start = min(
            parent.archive.first(key) or datetime.now().timestamp() for key in parent.samples
        )
        self.start = QDateEdit(
            QDate.fromString(datetime.fromtimestamp(start).strftime("%Y-%m-%d"), "yyyy-MM-dd")
        )
        self.end = QDateEdit(QDate.currentDate())
        dates = QHBoxLayout()
        for caption, widget in (("Dal", self.start), ("Al", self.end)):
            dates.addWidget(label(caption))
            widget.setDisplayFormat("dd/MM/yyyy")
            widget.setCalendarPopup(True)
            widget.setLocale(locale())
            widget.setMaximumDate(QDate.currentDate())
            dates.addWidget(widget, 1)
        layout.addLayout(dates)
        self.step = QComboBox()
        for value in sharing.STEPS:
            name = (
                t("Ogni minuto, con dettaglio")
                if value == 1
                else t("Medie ed estremi ogni {} min").format(value)
            )
            self.step.addItem(name, value)
        layout.addWidget(self.step)
        self.original = QCheckBox("Formato TempPro · un CSV per termometro")
        layout.addWidget(self.original)
        self.email = QCheckBox("Invia il CSV via email")
        layout.addWidget(self.email)
        self.mail_fields = QWidget()
        form = QFormLayout(self.mail_fields)
        form.setContentsMargins(0, 0, 0, 0)
        self.sender = QLineEdit()
        self.to = QLineEdit()
        self.host = QLineEdit()
        self.login = QLineEdit()
        self.login.setPlaceholderText("Come il mittente")
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.Password)
        self.password.setPlaceholderText("Solo per questo invio")
        self.security = QComboBox()
        self.security.addItems(["TLS", "STARTTLS"])
        self.port = QSpinBox()
        self.port.setRange(1, 65535)
        self.port.setValue(465)
        self.security.currentIndexChanged.connect(lambda i: self.port.setValue(587 if i else 465))
        row = QHBoxLayout()
        row.addWidget(self.security)
        row.addWidget(self.port)
        for name, value in (
            ("Mittente", self.sender),
            ("Destinatario", self.to),
            ("Server SMTP", self.host),
            ("Sicurezza e porta", row),
            ("Utente", self.login),
            ("Password", self.password),
        ):
            form.addRow(name, value)
        layout.addWidget(self.mail_fields)
        self.mail_fields.hide()
        self.email.toggled.connect(self.mail_fields.setVisible)
        self.info = label(
            "Intere giornate locali, date incluse. Solo misurazioni reali.", 13, MUTED
        )
        self.info.setWordWrap(True)
        layout.addWidget(self.info)
        row = QHBoxLayout()
        self.close_btn = QPushButton("Chiudi")
        self.close_btn.clicked.connect(self.reject)
        self.save = QPushButton("Salva CSV…")
        self.save.clicked.connect(self.start_export)
        self.email.toggled.connect(self.describe)
        self.original.toggled.connect(self.describe)
        self.sensors.itemChanged.connect(self.describe)
        row.addWidget(self.close_btn)
        row.addWidget(self.save)
        layout.addLayout(row)
        self.result_ready.connect(self.completed)

    def describe(self, *args):
        count = sum(
            self.sensors.item(i).checkState() == Qt.Checked for i in range(self.sensors.count())
        )
        original = self.original.isChecked()
        for i, step in enumerate(sharing.STEPS):
            caption = (
                f"{step} min"
                if original
                else (
                    t("Ogni minuto, con dettaglio")
                    if step == 1
                    else t("Medie ed estremi ogni {} min").format(step)
                )
            )
            self.step.setItemText(i, caption)
        if self.email.isChecked():
            self.save.setText(t("Invia email…"))
        elif original and count > 1:
            self.save.setText(t("Salva ZIP…"))
        else:
            self.save.setText(t("Salva CSV…"))
        self.info.setText(
            t("Prima misura di ogni intervallo. Più CSV vengono salvati in uno ZIP.")
            if original
            else t("Intere giornate locali, date incluse. Solo misurazioni reali.")
        )

    def toggle(self, checked):
        for i in range(self.sensors.count()):
            self.sensors.item(i).setCheckState(Qt.Checked if checked else Qt.Unchecked)

    def update_all(self):
        self.all_sensors.setChecked(
            all(
                self.sensors.item(i).checkState() == Qt.Checked for i in range(self.sensors.count())
            )
        )

    def options(self):
        def midnight(widget):
            return datetime.combine(widget.date().toPython(), datetime.min.time())

        start = int(midnight(self.start).timestamp())
        end = int((midnight(self.end) + timedelta(days=1)).timestamp()) - 1
        keys = tuple(
            r.data(Qt.UserRole)
            for r in map(self.sensors.item, range(self.sensors.count()))
            if r.checkState() == Qt.Checked
        )
        if not keys or start > end:
            raise ValueError("Controlla le date e seleziona almeno un registro.")
        return sharing.Options(
            keys,
            start,
            end,
            self.step.currentData(),
            self.original.isChecked(),
            self.parent().unit.isChecked(),
        )

    def start_export(self):
        if self.running:
            return
        try:
            options = self.options()
            path = mail = None
            if self.email.isChecked():
                sender = self.sender.text().strip()
                to = self.to.text().strip()
                sharing.message(sender, to, b"")
                mail = (
                    sender,
                    to,
                    self.host.text().strip(),
                    self.port.value(),
                    self.login.text().strip() or sender,
                    self.password.text(),
                    self.security.currentIndex() == 0,
                )
                if not mail[2] or not mail[5]:
                    raise ValueError("Inserisci server e password.")
                if (
                    QMessageBox.question(
                        self,
                        "Conferma invio",
                        f"Inviare il CSV di {len(options.keys)} registri a {to}?",
                        QMessageBox.Yes | QMessageBox.No,
                        QMessageBox.No,
                    )
                    != QMessageBox.Yes
                ):
                    return
                self.password.clear()
            else:
                path, _ = QFileDialog.getSaveFileName(
                    self,
                    "Salva registri",
                    "TempPro.zip" if options.bundled else "Termometri.csv",
                    "ZIP (*.zip)" if options.bundled else "CSV (*.csv)",
                )
                if not path:
                    return
        except ValueError as exc:
            self.info.setText(str(exc))
            return
        self.running = True
        self.setEnabled(False)
        self.info.setText("Esportazione in corso…")
        db = self.parent().archive.path

        def run():
            try:
                n = deliver(db, options, path, mail)
                text = (
                    "Esportazione salvata" if path else "Email accettata dal server"
                ) + f" · {n} righe"
            except ValueError as exc:
                text = str(exc)
            except Exception:
                text = (
                    "Controlla percorso e spazio libero."
                    if path
                    else "Invio non confermato. Controlla server e credenziali."
                )
            self.result_ready.emit(text)

        Thread(target=run, name="Esporta registri", daemon=True).start()

    def completed(self, text):
        self.running = False
        self.setEnabled(True)
        self.info.setText(text)

    def done(self, result):
        if not self.running:
            self.password.clear()
            super().done(result)
