"""Ricerca passiva. I risultati restano in memoria fino alla scelta dell'utente."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QFrame, QHBoxLayout, QPushButton, QScrollArea,
                               QVBoxLayout, QWidget)

from .language import t
from .protocol import HISTORY_MODELS, number
from .widgets import label, set_short, MUTED, TEAL, INK

VISIBLE_SECONDS = 90


class Nearby:
    """Una voce per indirizzo completo, incluso l'eventuale canale di una stazione."""

    def __init__(self):
        self.items = {}

    def record(self, sample, now):
        previous = self.items.get(sample.address)
        if previous is None or sample.at >= previous.at:
            self.items[sample.address] = sample
        self.expire(now)

    def expire(self, now):
        for key, sample in list(self.items.items()):
            if not -2 <= now - sample.at <= VISIBLE_SECONDS:
                del self.items[key]


class Result(QPushButton):
    """L'intera riga è selezionabile con mouse o tastiera."""

    def __init__(self):
        super().__init__()
        self.model = None
        self.setObjectName("sensor")
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(78)
        row = QHBoxLayout(self)
        row.setContentsMargins(15, 11, 16, 11)
        row.setSpacing(12)
        tick = QCheckBox()
        tick.setFocusPolicy(Qt.NoFocus)
        self.toggled.connect(tick.setChecked)
        row.addWidget(tick)
        left = QVBoxLayout()
        self.title = label("", 16, INK, True)
        self.details = label("", 13, MUTED)
        left.addWidget(self.title)
        left.addWidget(self.details)
        row.addLayout(left, 1)
        right = QVBoxLayout()
        self.reading = label("", 16, TEAL, True)
        self.signal = label("", 13, MUTED)
        right.addWidget(self.reading, 0, Qt.AlignRight)
        right.addWidget(self.signal, 0, Qt.AlignRight)
        row.addLayout(right)
        for child in self.findChildren(QWidget):
            child.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.replace_button = QPushButton()
        self.replace_button.setCursor(Qt.PointingHandCursor)
        row.addWidget(self.replace_button)

    def display(self, sample, fahr):
        if self.model != sample.model:
            self.setChecked(False)
            self.model = sample.model
        self.title.setText(f"{sample.model}  ·  {sample.code}")
        self.details.setText(t("Con storico" if sample.model in HISTORY_MODELS else "Solo diretta"))
        unit = "°F" if fahr else "°C"
        self.reading.setText(f"{number(sample.celsius, fahr)} {unit}   ·   {sample.humidity} %")
        self.signal.setText(f"{sample.rssi} dBm")
        self.setToolTip(sample.address)
        self.replace_button.setText(t("Sostituisci…"))
        self.replace_button.setAccessibleName(f"{t('Sostituisci…')} {sample.model} · {sample.code}")
        self.setAccessibleName(" · ".join(w.text() for w in
                                          (self.title, self.details, self.reading, self.signal)))


class SavedResult(QFrame):
    """Una scheda già presente nel registro ha un comando separato dalla selezione."""

    def __init__(self, sample, alias, panel):
        super().__init__()
        self.setObjectName("card")
        self.setMinimumHeight(104)
        box = QVBoxLayout(self)
        box.setContentsMargins(15, 11, 15, 11)
        top = QHBoxLayout()
        self.title = label("", 16, INK, True)
        self.title.setProperty("userText", True)
        self.alias = alias
        top.addWidget(self.title, 1)
        self.reading = label("", 15, TEAL, True)
        top.addWidget(self.reading)
        box.addLayout(top)
        bottom = QHBoxLayout()
        text = QVBoxLayout()
        self.status = label("", 13, TEAL, True)
        self.details = label("", 13, MUTED)
        text.addWidget(self.status)
        text.addWidget(self.details)
        bottom.addLayout(text, 1)
        self.restore = QPushButton()
        self.restore.setObjectName("confirmSensors")
        self.restore.setCursor(Qt.PointingHandCursor)
        key = sample.address
        self.restore.clicked.connect(lambda: panel.restore_saved(key))
        bottom.addWidget(self.restore)
        box.addLayout(bottom)
        self.setToolTip(key)

    def display(self, sample, fahr):
        name = self.alias or f"{sample.model} · {sample.code}"
        set_short(self.title, name, 210)
        self.status.setText(t("Rimosso · Storico conservato"))
        model = f"{sample.model} · {sample.code} · " if self.alias else ""
        self.details.setText(f"{model}{sample.rssi} dBm")
        unit = "°F" if fahr else "°C"
        self.reading.setText(f"{number(sample.celsius, fahr)} {unit}   ·   {sample.humidity} %")
        self.restore.setText(t("Ripristina"))
        self.restore.setAccessibleName(f"{t('Ripristina')} {name} · {sample.code}")


class SearchPanel(QFrame):
    def __init__(self, window):
        super().__init__()
        self.setObjectName("empty")
        self.window_ref = window
        self.rows = {}
        self.restores = {}
        self.issue = False
        box = QVBoxLayout(self)
        box.setContentsMargins(22, 21, 22, 20)
        box.setSpacing(12)
        box.addWidget(label("Termometri vicini", 22, INK, True))
        self.info = label("", 14, MUTED)
        self.info.setWordWrap(True)
        box.addWidget(self.info)
        self.list = QScrollArea()
        self.list.setWidgetResizable(True)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        inner = QWidget()
        inner.setObjectName("list")
        self.choices = QVBoxLayout(inner)
        self.choices.setContentsMargins(0, 0, 4, 0)
        self.choices.setSpacing(9)
        self.choices.addStretch()
        self.list.setWidget(inner)
        box.addWidget(self.list, 1)
        self.wait = label("", 16, TEAL, True)
        self.wait.setWordWrap(True)
        self.wait.setAlignment(Qt.AlignCenter)
        box.addWidget(self.wait, 1)
        self.note = label("", 13, MUTED)
        self.note.setWordWrap(True)
        box.addWidget(self.note)
        actions = QHBoxLayout()
        self.qr = QPushButton("Aggiungi da QR…")
        self.qr.clicked.connect(window.scan_qr)
        actions.addWidget(self.qr)
        actions.addStretch()
        self.cancel = QPushButton("Annulla")
        self.cancel.clicked.connect(window.cancel_search)
        actions.addWidget(self.cancel)
        self.add = QPushButton()
        self.add.setObjectName("confirmSensors")
        self.add.clicked.connect(self.confirm)
        actions.addWidget(self.add)
        box.addLayout(actions)

    def checked(self):
        return [key for key, row in self.rows.items() if row.isChecked()]

    def count_changed(self, checked=None):
        if checked is not None:
            self.issue = False
        n = len(self.checked())
        self.add.setEnabled(n > 0)
        self.add.setText(t("Aggiungi") + (f" ({n})" if n else ""))

    def clear_selection(self):
        self.issue = False
        for row in self.rows.values():
            row.setChecked(False)

    def refresh(self):
        w = self.window_ref
        current = w.nearby.items
        for group, archived in ((self.rows, False), (self.restores, True)):
            for key in list(group):
                if key not in current or (key in w.retired) != archived:
                    row = group.pop(key)
                    self.choices.removeWidget(row)
                    row.hide()
                    row.deleteLater()
        for key, sample in current.items():
            saved = key in w.retired
            group = self.restores if saved else self.rows
            row = group.get(key)
            if row is None:
                if saved:
                    row = SavedResult(sample, w.archive.settings(key).alias, self)
                    self.choices.insertWidget(len(self.restores), row)
                else:
                    row = Result()
                    row.toggled.connect(self.count_changed)
                    row.replace_button.clicked.connect(
                        lambda checked=False, k=key: self.start_replacement(k)
                    )
                    self.choices.insertWidget(self.choices.count() - 1, row)
                group[key] = row
                row.show()
            row.display(sample, w.unit.isChecked())
            if not saved:
                row.replace_button.setVisible(bool(w.samples or w.retired))
        self.list.setVisible(bool(current))
        self.wait.setVisible(not current)
        self.wait.setText(t("Cerco termometri…") if w.radio_ok else w.state.text())
        if self.restores and self.rows:
            self.info.setText(t("Per cambiare termometro usa Sostituisci. Per riattivare lo stesso, usa Ripristina."))
        elif self.restores:
            self.info.setText(t("Ripristina un termometro rimosso o seleziona quelli nuovi."))
        elif current and (w.samples or w.retired):
            self.info.setText(t("Seleziona i termometri da aggiungere o premi Sostituisci per continuare il registro di una stanza."))
        elif current:
            self.info.setText(t("Seleziona i termometri da aggiungere. La ricerca continua."))
        else:
            self.info.setText(t("Accendi i termometri e avvicinali al PC. Il primo segnale può richiedere un minuto."))
        if self.issue:
            self.note.setText(t("Elenco cambiato o salvataggio non riuscito. Controlla la selezione."))
        elif self.restores:
            self.note.setText(t("Il ripristino mantiene nome, impostazioni e storico."))
        elif current:
            self.note.setText(t("Lo storico disponibile verrà scaricato automaticamente."))
        else:
            self.note.setText(t("Qui trovi i termometri nuovi e quelli rimossi dalla lista."))
        self.add.setVisible(bool(self.rows) or not self.restores)
        self.cancel.setVisible(bool(w.samples))
        self.count_changed()

    def start_replacement(self, key):
        from .replacement import ReplacementDialog

        w = self.window_ref
        w.refresh_search()
        sensor = w.nearby.items.get(key)
        if sensor is None or key in w.retired or key in w.samples:
            return
        dialog = ReplacementDialog(w, sensor)
        dialog.setAttribute(Qt.WA_DeleteOnClose)
        dialog.open()

    def restore_saved(self, key):
        if not self.window_ref.restore_nearby(key):
            self.issue = True
            self.refresh()

    def confirm(self):
        keys = self.checked()
        if keys and not self.window_ref.enroll_nearby(keys):
            self.issue = True
            self.refresh()
