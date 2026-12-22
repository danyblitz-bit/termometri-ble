"""Associazione QR e gestione delle sorgenti locali."""

from dataclasses import asdict
import json
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QListWidget,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
)
from . import qr
from .wireless import PATHS, Source
from .widgets import label, MUTED, TEAL


class QRDialog(QDialog):
    frame = Signal(object)
    result = Signal(str, str)

    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Aggiungi da QR")
        self.setMinimumWidth(435)
        self.reader = None
        self.key = None
        layout = QVBoxLayout(self)
        layout.addWidget(label("Codice del termometro", 17, TEAL, True))
        self.preview = label("")
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.hide()
        layout.addWidget(self.preview)
        self.info = label("Scegli una foto o inquadra il QR con la fotocamera.", 14, MUTED)
        self.info.setWordWrap(True)
        layout.addWidget(self.info)
        row = QHBoxLayout()
        self.image = QPushButton("Apri immagine…")
        self.image.clicked.connect(self.open_file)
        self.camera = QPushButton("Usa fotocamera")
        self.camera.clicked.connect(self.capture)
        row.addWidget(self.image)
        row.addWidget(self.camera)
        layout.addLayout(row)
        self.text = QLineEdit()
        self.text.setPlaceholderText("Oppure incolla l’indirizzo Bluetooth del QR")
        layout.addWidget(self.text)
        add = QPushButton("Aggiungi")
        add.clicked.connect(lambda: self.resolve(self.text.text(), ""))
        layout.addWidget(add)
        add.setDefault(True)
        self.frame.connect(self.show_frame)
        self.result.connect(self.resolve)

    def open_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Leggi QR", "", "Immagini (*.png *.jpg *.jpeg *.webp *.bmp)"
        )
        if path:
            try:
                self.resolve(qr.read_file(path), "")
            except (OSError, ValueError) as exc:
                self.info.setText(str(exc))

    def capture(self):
        self.camera.setEnabled(False)
        self.image.setEnabled(False)
        self.info.setText("Inquadra un solo codice. Chiudi per interrompere.")
        self.reader = qr.Camera(self.frame.emit, self.result.emit)
        self.reader.start()

    def show_frame(self, img):
        if self.reader:
            self.preview.setPixmap(QPixmap.fromImage(img).scaled(400, 265, Qt.KeepAspectRatio))
            self.preview.show()

    def stop(self):
        if self.reader:
            self.reader.stop.set()
            self.reader.join(timeout=2)
            self.reader = None
        self.preview.hide()
        self.camera.setEnabled(True)
        self.image.setEnabled(True)

    def resolve(self, text, error):
        self.stop()
        try:
            if error:
                raise ValueError(error)
            self.key = qr.address(text)
            self.accept()
        except ValueError as exc:
            self.info.setText(str(exc))

    def done(self, result):
        self.stop()
        super().done(result)


def sources(config):
    parsed = json.loads(config.value("network", "[]"))
    return {s.address: s for s in (Source(**obj) for obj in parsed)}


def save_sources(config, items):
    config.setValue("network", json.dumps([asdict(s) for s in items.values()]))


class NetworkDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Sorgenti locali indipendenti da TempPro")
        self.setMinimumWidth(500)
        self.items = dict(parent.sources)
        layout = QVBoxLayout(self)
        layout.addWidget(label("Sorgenti locali", 17, TEAL, True))
        self.list = QListWidget()
        self.list.setMaximumHeight(125)
        layout.addWidget(self.list)
        remove = QPushButton("Scollega selezionato e conserva lo storico")
        remove.clicked.connect(self.remove)
        layout.addWidget(remove)
        form = QFormLayout()
        self.name = QLineEdit()
        self.name.setMaxLength(30)
        self.kind = QComboBox()
        self.kind.addItems(list(PATHS))
        self.host = QLineEdit()
        self.host.setPlaceholderText("192.168.1.25 oppure 192.168.1.25:8080")
        self.channel = QLineEdit()
        self.seconds = QSpinBox()
        self.seconds.setRange(10, 3600)
        self.seconds.setSuffix(" s")
        self.seconds.setValue(60)
        self.kind.currentTextChanged.connect(self.configure)
        for title, field in (
            ("Nome", self.name),
            ("Protocollo", self.kind),
            ("IP locale", self.host),
            ("Percorso o topic", self.channel),
            ("Lettura o riconnessione", self.seconds),
        ):
            form.addRow(title, field)
        self.configure(self.kind.currentText())
        layout.addLayout(form)
        add = QPushButton("Aggiungi alla lista")
        add.clicked.connect(self.add)
        layout.addWidget(add)
        self.info = label(
            "Solo rete locale senza autenticazione. Premi Salva per applicare le modifiche.",
            13,
            MUTED,
        )
        self.info.setWordWrap(True)
        layout.addWidget(self.info)
        row = QHBoxLayout()
        for caption, action in (("Annulla", self.reject), ("Salva", self.accept)):
            button = QPushButton(caption)
            button.clicked.connect(action)
            row.addWidget(button)
        layout.addLayout(row)
        parent.network_status.connect(self.refresh)
        self.refresh()

    def configure(self, kind):
        self.channel.setEnabled(kind in ("MQTT", "HTTP JSON"))
        self.channel.setText(PATHS[kind])
        self.channel.setPlaceholderText("es. casa/sala")

    def refresh(self, *args):
        row = self.list.currentRow()
        self.list.clear()
        for key, s in self.items.items():
            state = self.parent().network_info.get(key, "In attesa")
            self.list.addItem(f"{s.label} · {s.kind} · {s.host} · {state}")
        if row >= 0:
            self.list.setCurrentRow(row)

    def add(self):
        try:
            src = Source(
                self.name.text().strip(),
                self.kind.currentText(),
                self.host.text().strip(),
                self.channel.text().strip() if self.channel.isEnabled() else "",
                self.seconds.value(),
            )
            self.items[src.address] = src
            self.refresh()
            self.info.setText("Premi Salva per collegare le sorgenti in elenco.")
        except ValueError as exc:
            self.info.setText(str(exc))

    def remove(self):
        row = self.list.currentRow()
        if row >= 0:
            del self.items[list(self.items)[row]]
            self.refresh()
