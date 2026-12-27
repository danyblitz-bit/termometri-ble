from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QHBoxLayout,
)
from .widgets import label, TEAL, MUTED
from .language import t


class Devices(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Gestisci termometri")
        self.setMinimumWidth(520)
        layout = QVBoxLayout(self)
        layout.addWidget(label("Termometri e stazioni", 18, TEAL, True))
        self.rows = QListWidget()
        layout.addWidget(self.rows)
        self.note = label(
            "La rimozione sospende la raccolta e gli avvisi. Puoi ripristinare il termometro qui o da Termometri vicini, con nome, impostazioni e storico.",
            14,
            MUTED,
        )
        self.note.setWordWrap(True)
        layout.addWidget(self.note)
        row = QHBoxLayout()
        self.toggle = QPushButton("Rimuovi dalla lista")
        self.toggle.clicked.connect(self.change)
        row.addWidget(self.toggle)
        self.open = QPushButton("Mostra grafico")
        self.open.clicked.connect(self.show_selected)
        row.addWidget(self.open)
        close = QPushButton("Chiudi")
        close.clicked.connect(self.reject)
        row.addWidget(close)
        layout.addLayout(row)
        self.rows.currentItemChanged.connect(self.selected)
        self.refresh()

    def refresh(self):
        w = self.parent()
        self.rows.clear()
        for key in list(w.samples) + sorted(w.archive.register.archived()):
            s = w.archive.last.get(key)
            if not s:
                continue
            state = t("Attivo" if key in w.samples else "Archiviato")
            name = w.archive.settings(key).alias
            item = QListWidgetItem(
                f"{name or s.model}   ·   {s.model}   ·   {s.code}   ·   {state}", self.rows
            )
            item.setData(Qt.UserRole, key)
            item.setToolTip(key)
            if key == w.selected:
                self.rows.setCurrentItem(item)
        if self.rows.currentRow() < 0 and self.rows.count():
            self.rows.setCurrentRow(0)
        self.selected()

    def selected(self, *args):
        item = self.rows.currentItem()
        self.key = item.data(Qt.UserRole) if item else None
        self.hide_selected = self.key in self.parent().samples
        self.toggle.setText(t("Rimuovi dalla lista" if self.hide_selected else "Ripristina"))
        self.toggle.setEnabled(bool(item))
        self.open.setEnabled(self.hide_selected)

    def change(self):
        if self.parent().set_archived(self.key, self.hide_selected):
            self.refresh()
        else:
            self.note.setText("Attendi la fine del trasferimento e riprova.")

    def show_selected(self):
        self.parent().select(self.key)
        self.accept()
