"""Supporto, riferimenti del produttore e passaggio esplicito all'app ufficiale."""

from pathlib import Path
from PySide6.QtCore import QStandardPaths, QUrl, Qt
from PySide6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QPushButton, QMessageBox
from PySide6.QtGui import QDesktopServices
from .widgets import label, TEAL, MUTED
from .language import t


class HelpDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Guida e informazioni…")
        self.setMinimumWidth(560)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 18)
        layout.setSpacing(11)
        layout.addWidget(label("Termometri BLE   2.2.1", 20, TEAL, True))

        def paragraph(text):
            value = label(t(text), 14, MUTED)
            value.setWordWrap(True)
            layout.addWidget(value)
            return value

        def button(row, caption, url):
            b = QPushButton(caption)
            b.setAutoDefault(False)
            b.clicked.connect(lambda: self.visit(url))
            row.addWidget(b)
            return b

        paragraph(
            "Usa Nome e avvisi per le soglie, la batteria e l’orologio. I messaggi restano consultabili anche se Windows silenzia una notifica."
        )
        row = QHBoxLayout()
        button(
            row,
            "Guida locale",
            QUrl.fromLocalFile(str(Path(__file__).resolve().parents[1] / "README.md")),
        )
        button(row, "Notifiche Windows", QUrl("ms-settings:notifications"))
        layout.addLayout(row)
        layout.addWidget(label("TempPro Wi-Fi", 17, TEAL, True))
        self.wifi = paragraph(
            "TP361, TP371 e TP371S · La ricezione diretta richiede un annuncio Bluetooth compatibile. Puoi importare le misure da CSV o ZIP Wi-Fi. L’account, la configurazione della rete e la condivisione cloud sono gestiti da TempPro Sensor."
        )
        row = QHBoxLayout()
        self.load = QPushButton("Importa da TempPro Sensor…")
        self.load.clicked.connect(self.open_import)
        row.addWidget(self.load)
        self.link = (
            Path(QStandardPaths.writableLocation(QStandardPaths.DesktopLocation))
            / "TempPro Sensor.lnk"
        )
        if self.link.is_file():
            button(row, "Apri TempPro in MSI App Player", QUrl.fromLocalFile(str(self.link)))
            paragraph(
                "Il collegamento apre l’app originale in MSI. La configurazione iniziale che richiede Bluetooth può richiedere un dispositivo Android fisico."
            )
        else:
            button(row, "TempPro Sensor", QUrl("https://temppro.com/pages/app"))
        layout.addLayout(row)
        layout.addWidget(label("Assistenza TempPro", 17, TEAL, True))
        contact = label("service@temppro.com", 14, MUTED)
        contact.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(contact)
        row = QHBoxLayout()
        button(row, "FAQ", QUrl("https://temppro.com/pages/faq"))
        button(row, "Contatta assistenza", QUrl("mailto:service@temppro.com"))
        self.register = button(
            row, "Registra prodotto", QUrl("https://temppro.com/pages/product-registration")
        )
        layout.addLayout(row)
        close = QPushButton("Chiudi")
        close.clicked.connect(self.reject)
        layout.addWidget(close, 0, Qt.AlignRight)

    def visit(self, url):
        if not QDesktopServices.openUrl(url):
            QMessageBox.warning(
                self, "Termometri BLE", "Windows non ha trovato un’app per aprire il collegamento."
            )

    def open_import(self):
        self.accept()
        self.parent().import_temppro()
