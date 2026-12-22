"""Registro delle notifiche leggibile anche con le notifiche Windows silenziate."""

from datetime import datetime
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QListWidget,
    QHBoxLayout,
    QPushButton,
    QListWidgetItem,
)
from PySide6.QtCore import Qt
from .widgets import label, TEAL
from .language import t, alert_text


class Inbox(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Avvisi")
        self.resize(625, 465)
        self.log = parent.archive.notices
        self.before = None
        layout = QVBoxLayout(self)
        self.count = label("", 17, TEAL, True)
        layout.addWidget(self.count)
        self.items = QListWidget()
        self.items.setWordWrap(True)
        self.items.itemActivated.connect(self.open_sensor)
        layout.addWidget(self.items)
        buttons = QHBoxLayout()
        self.more = QPushButton("Precedenti")
        self.more.clicked.connect(self.load)
        buttons.addWidget(self.more)
        self.read = QPushButton("Segna tutti come letti")
        self.read.clicked.connect(self.mark)
        buttons.addWidget(self.read)
        close = QPushButton("Chiudi")
        close.clicked.connect(self.accept)
        buttons.addWidget(close)
        layout.addLayout(buttons)
        self.load()

    def load(self):
        data = self.log.recent(limit=101, before=self.before)
        self.more.setEnabled(len(data) > 100)
        n = self.log.unread()
        self.count.setText(
            f"{t('Avvisi da leggere')} · {n}" if data else "Nessun avviso registrato"
        )
        self.read.setEnabled(n > 0)
        for event in data[:100]:
            stamp = datetime.fromtimestamp(event.at).strftime("%d/%m/%Y   %H:%M:%S")
            bullet = "●  " if not event.seen else ""
            item = QListWidgetItem(
                f"{bullet}{event.title}    ·    {stamp}\n{alert_text(event.text)}", self.items
            )
            item.setData(Qt.UserRole, event.address)
            self.before = event.id

    def mark(self):
        self.log.mark_read()
        self.parent().refresh_inbox()
        self.before = None
        self.items.clear()
        self.load()

    def open_sensor(self, row):
        key = row.data(Qt.UserRole)
        if key in self.parent().samples:
            self.parent().select(key)
            self.accept()
