"""Operazioni TempPro disponibili offline, separate dalla configurazione del produttore."""

from contextlib import closing
from datetime import datetime
from pathlib import Path
from threading import Thread
import sqlite3
from zipfile import BadZipFile
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QSpinBox,
)
from . import temppro
from .archive import Archive
from .protocol import LIVE_MODELS, WIFI_MODELS
from .widgets import label, TEAL, MUTED
from .language import t


def open_records(path, mac, model, name, order, channel):
    suffix = path.suffix.lower()
    if suffix in (".sqlite", ".sqlite3", ".db"):
        return list(temppro.read_android(path))
    if suffix == ".zip":
        return list(temppro.read_wifi_zip(path, mac, model, name, channel))
    if suffix == ".csv":
        data = path.read_text(encoding="utf-8-sig")
        return list(temppro.read_csv(data, mac, model, name, order, channel))
    raise ValueError("Seleziona un CSV, un archivio ZIP Wi-Fi o una copia SQLite di TempPro.")


class ImportDialog(QDialog):
    loaded = Signal(object, str)
    saved = Signal(object, object)

    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Importa da TempPro Sensor")
        self.setMinimumWidth(525)
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.addWidget(label("Storico TempPro", 18, TEAL, True))
        intro = label(
            "Puoi importare un CSV esportato dall’app originale, un archivio ZIP Wi-Fi di un solo dispositivo o una copia del database Android. I campioni mancanti restano vuoti.",
            14,
            MUTED,
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self.path = None
        self.busy = False
        self.keys = set()
        self.file = QPushButton("Scegli file…")
        self.file.clicked.connect(self.choose)
        layout.addWidget(self.file)
        self.target = QComboBox()
        self.target.addItem(t("Nuovo termometro"), None)
        for key, sample in parent.samples.items():
            if sample.model in LIVE_MODELS:
                self.target.addItem(
                    f"{parent.preferences[key].alias or sample.model} · {sample.code}", key
                )
        self.target.currentIndexChanged.connect(self.configure)
        self.mac = QLineEdit()
        self.mac.setPlaceholderText("AA:BB:CC:DD:EE:FF")
        self.name = QLineEdit()
        self.name.setMaxLength(30)
        self.model = QComboBox()
        self.model.addItems(sorted(WIFI_MODELS) + sorted(LIVE_MODELS - WIFI_MODELS))
        self.channel = QSpinBox()
        self.channel.setRange(0, 3)
        self.dates = QComboBox()
        self.dates.addItems([t("Giorno / mese / anno"), t("Mese / giorno / anno")])
        self.form = QFormLayout()
        for title, field in (
            ("Destinazione", self.target),
            ("Modello", self.model),
            ("Nome", self.name),
            ("Indirizzo Bluetooth", self.mac),
            ("Canale della stazione", self.channel),
            ("Date nel CSV", self.dates),
        ):
            self.form.addRow(title, field)
        layout.addLayout(self.form)
        self.info = label("Le impostazioni e gli avvisi esistenti saranno conservati.", 13, MUTED)
        self.info.setWordWrap(True)
        layout.addWidget(self.info)
        row = QHBoxLayout()
        close = QPushButton("Chiudi")
        close.clicked.connect(self.reject)
        row.addWidget(close)
        self.run = QPushButton("Verifica e importa…")
        self.run.setEnabled(False)
        self.run.clicked.connect(self.load)
        row.addWidget(self.run)
        layout.addLayout(row)
        self.loaded.connect(self.preview)
        self.saved.connect(self.complete)

    def choose(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Apri storico TempPro",
            "",
            "Archivio TempPro (*.csv *.zip *.db *.sqlite *.sqlite3)",
        )
        if not path:
            return
        self.path = Path(path)
        self.file.setText(self.path.name[:45])
        self.configure()
        self.run.setEnabled(True)

    def configure(self):
        key = self.target.currentData()
        android = bool(self.path and self.path.suffix.lower() in (".sqlite", ".db", ".sqlite3"))
        self.target.setEnabled(not android)
        for field in (self.mac, self.model, self.channel, self.name):
            field.setEnabled(not android and not key)
        self.dates.setEnabled(bool(self.path and self.path.suffix.lower() == ".csv"))
        if key and not android:
            mac, _, ch = key.partition("/")
            self.mac.setText(mac)
            self.channel.setValue(int(ch or "0"))
            self.name.setText(self.parent().preferences[key].alias)
            self.model.setCurrentText(self.parent().samples[key].model)
        else:
            self.channel.setValue(0)
            self.name.clear()
            self.mac.clear()
        if android:
            self.info.setText("Modelli e indirizzi verranno letti dalla copia Android.")

    def load(self):
        params = (
            self.path,
            self.mac.text(),
            self.model.currentText(),
            self.name.text().strip(),
            "mdy" if self.dates.currentIndex() else "dmy",
            self.channel.value(),
        )
        if self.path.resolve() == self.parent().archive.path:
            self.info.setText("Seleziona un archivio TempPro esterno.")
            return
        self.busy = True
        self.setEnabled(False)
        self.info.setText("Controllo dei dati in corso…")

        def run():
            try:
                rows = open_records(*params)
                self.loaded.emit(rows, "")
            except (
                BadZipFile,
                ValueError,
                OSError,
                RuntimeError,
                sqlite3.Error,
                TypeError,
                AttributeError,
                OverflowError,
            ) as exc:
                self.loaded.emit([], str(exc)[:180])

        Thread(target=run, daemon=True, name="Leggi TempPro").start()

    def preview(self, rows, error):
        if not rows:
            self.complete(None, error or "Nessuna misura valida nel file.")
            return
        keys = {r.sample.address for r in rows}
        if keys.intersection(self.parent().retired):
            self.complete(
                None,
                "Il file contiene un sensore sostituito. Verifica gli intervalli nel Registro.",
            )
            return

        def date(at):
            return datetime.fromtimestamp(at).strftime("%d/%m/%Y")

        start = date(min(r.sample.at for r in rows))
        end = date(max(r.sample.at for r in rows))
        title = " · ".join(sorted({r.sample.code for r in rows}))
        self.setEnabled(True)
        if (
            QMessageBox.question(
                self,
                "Conferma importazione",
                f"{len(rows)} misure dal {start} al {end} per {title}. Aggiungerle al registro?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            != QMessageBox.Yes
        ):
            self.complete(None, "Importazione annullata.")
            return
        self.setEnabled(False)
        self.info.setText("Importazione in corso…")
        target = self.parent().archive.path

        def write():
            try:
                with closing(Archive(target)) as db:
                    count = temppro.store_readings(db, rows)
                    last = {k: db.last[k] for k in keys}
                self.saved.emit(last, f"Importazione completata · {count} nuove misure")
            except (ValueError, sqlite3.Error, OSError, KeyError) as exc:
                self.saved.emit(None, str(exc)[:180])

        Thread(target=write, daemon=True, name="Importa TempPro").start()

    def complete(self, last, message):
        self.busy = False
        self.setEnabled(True)
        self.info.setText(message)
        if last:
            w = self.parent()
            w.archive.refresh_views()
            for k, s in last.items():
                if k not in w.archive.last or w.archive.last[k].at < s.at:
                    w.archive.last[k] = s
                    w.samples[k] = s
                    w.live.discard(k)
                if k not in w.tiles:
                    w.add_tile(w.samples[k])
            w.select(next(iter(last)))
            w.footer.setText(message)
            self.accept()

    def done(self, result):
        if not self.busy:
            super().done(result)
