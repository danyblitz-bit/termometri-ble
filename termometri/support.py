"""Supporto, riferimenti del produttore e passaggio esplicito all'app ufficiale."""

from pathlib import Path
from PySide6.QtCore import QStandardPaths, QUrl, Qt
from PySide6.QtWidgets import (
    QComboBox,
    QTextBrowser,
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QMessageBox,
)
from PySide6.QtGui import QDesktopServices
from .branding import CONTACT, show_contact
from .widgets import label, TEAL, MUTED
from .language import t
from .version import VERSION


class LocalManual(QDialog):
    """Guida inclusa anche quando Windows non associa i file Markdown a un lettore."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Termometri BLE · Guida locale")
        self.resize(820, 680)
        self.base = Path(__file__).resolve().parents[1]
        self.sections = QComboBox()
        for caption, path in (
            ("Guida all’uso", "GUIDA.md"),
            ("Ricerca e schermate", "docs/README.md"),
            ("Presentazione e avvio", "README.md"),
            ("Confronto con TempPro Sensor", "VERIFICA_FUNZIONI.md"),
            ("Compilazione per Windows", "packaging/windows/README.md"),
            ("Componenti di terze parti", "LICENSES/NOTICE.txt"),
        ):
            if (self.base / path).is_file():
                self.sections.addItem(caption, path)
        self.browser = QTextBrowser()
        self.browser.setOpenLinks(False)
        self.browser.setOpenExternalLinks(False)
        self.browser.anchorClicked.connect(self.follow)
        self.sections.currentIndexChanged.connect(self.render)
        layout = QVBoxLayout(self)
        layout.addWidget(self.sections)
        layout.addWidget(self.browser, 1)
        close = QPushButton("Chiudi")
        close.clicked.connect(self.accept)
        layout.addWidget(close, 0, Qt.AlignRight)
        self.render()

    def render(self):
        relative = self.sections.currentData()
        if not relative:
            self.browser.setPlainText("Guida non disponibile.")
            return
        path = self.base / relative
        self.browser.document().setBaseUrl(QUrl.fromLocalFile(str(path.parent) + "/"))
        content = path.read_text(encoding="utf-8-sig")
        if path.suffix == ".md":
            self.browser.setMarkdown(content)
        else:
            self.browser.setPlainText(content)
        self.browser.verticalScrollBar().setValue(0)

    def follow(self, url):
        if url.scheme() == "https" or url.toString() == "mailto:" + CONTACT:
            QDesktopServices.openUrl(url)
            return
        if url.path():
            dest = self.browser.document().baseUrl().resolved(url)
            if not dest.isLocalFile():
                return
            path = Path(dest.toLocalFile()).resolve()
            if not path.is_relative_to(self.base):
                return
            page = self.sections.findData(path.relative_to(self.base).as_posix())
            if page < 0:
                return
            self.sections.setCurrentIndex(page)
        if url.fragment():
            self.browser.scrollToAnchor(url.fragment())


class HelpDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Guida e informazioni…")
        self.setMinimumWidth(560)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 18)
        layout.setSpacing(11)
        layout.addWidget(label(f"Termometri BLE   {VERSION}", 20, TEAL, True))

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
        manual = QPushButton("Guida locale")
        manual.setAutoDefault(False)
        manual.clicked.connect(self.show_manual)
        row.addWidget(manual)
        self.studio = QPushButton("Odd Studios")
        self.studio.setAutoDefault(False)
        self.studio.setToolTip(t("Contatti"))
        self.studio.clicked.connect(lambda: show_contact(self))
        row.addWidget(self.studio)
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

    def show_manual(self):
        dialog = LocalManual(self)
        dialog.exec()
        dialog.deleteLater()

    def visit(self, url):
        if not QDesktopServices.openUrl(url):
            QMessageBox.warning(
                self, "Termometri BLE", "Windows non ha trovato un’app per aprire il collegamento."
            )

    def open_import(self):
        self.accept()
        self.parent().import_temppro()
