"""Passaggio dalla ricerca BLE al registro della stanza, solo su conferma."""

import logging
import sqlite3

from PySide6.QtCore import QDateTime, Qt
from PySide6.QtWidgets import (QComboBox, QDateTimeEdit, QDialog, QFormLayout, QHBoxLayout,
                               QListView, QPushButton, QVBoxLayout)

from .language import locale, t
from .widgets import label, MUTED, TEAL, TEMP


class ReplacementDialog(QDialog):
    def __init__(self, window, sensor):
        super().__init__(window)
        self.sensor = sensor
        self.setWindowTitle(t("Cambio di termometro"))
        self.setMinimumWidth(480)
        self.resize(540, 360)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(23, 21, 23, 20)
        layout.setSpacing(12)
        layout.addWidget(label(t("Nuovo termometro"), 14, MUTED, True))
        layout.addWidget(label(f"{sensor.model}  ·  {sensor.code}", 22, TEAL, True))
        layout.addWidget(label(sensor.address, 13, MUTED))
        form = QFormLayout()
        form.setVerticalSpacing(12)
        self.previous = QComboBox()
        self.previous.setView(QListView())
        self.previous.addItem(t("Scegli una stanza…"), None)
        for key in window.replacement_candidates():
            old = window.archive.last[key]
            name = window.archive.settings(key).alias
            text = f"{old.model} · {old.code}"
            if name:
                text = f"{name} · {text}"
            if key in window.retired:
                text += " · " + t("Archiviato")
            self.previous.addItem(text, key)
            self.previous.setItemData(self.previous.count()-1, key, Qt.ToolTipRole)
        self.previous.setAccessibleName(t("Termometro da sostituire"))
        self.previous.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        form.addRow(t("Termometro da sostituire"), self.previous)
        self.since = QDateTimeEdit(QDateTime.currentDateTime())
        self.since.setDisplayFormat("dd/MM/yyyy  HH:mm")
        self.since.setCalendarPopup(True)
        self.since.setLocale(locale())
        self.since.setAccessibleName(t("A partire dal"))
        form.addRow(t("A partire dal"), self.since)
        layout.addLayout(form)
        note = label(t("La stanza mantiene il nome, le soglie, gli avvisi e lo storico. "
                       "Dal minuto scelto il grafico userà il nuovo termometro."), 14, MUTED)
        note.setWordWrap(True)
        layout.addWidget(note)
        self.error = label("", 13, TEMP, True)
        self.error.setWordWrap(True)
        self.error.hide()
        layout.addWidget(self.error)
        layout.addStretch()
        actions = QHBoxLayout()
        actions.addStretch()
        cancel = QPushButton(t("Annulla"))
        cancel.clicked.connect(self.reject)
        cancel.setDefault(True)
        actions.addWidget(cancel)
        self.confirm = QPushButton(t("Continua il registro"))
        self.confirm.setObjectName("confirmSensors")
        self.confirm.setAutoDefault(False)
        self.confirm.setEnabled(False)
        self.confirm.clicked.connect(self.apply)
        actions.addWidget(self.confirm)
        layout.addLayout(actions)
        self.previous.currentIndexChanged.connect(self.changed)

    def changed(self):
        self.confirm.setEnabled(self.previous.currentData() is not None)
        self.error.hide()

    def apply(self):
        key = self.previous.currentData()
        if not key:
            return
        since = self.since.dateTime().toSecsSinceEpoch() // 60 * 60
        try:
            self.parent().replace_nearby(key, self.sensor, since)
        except (ValueError, sqlite3.Error) as exc:
            if isinstance(exc, sqlite3.Error):
                logging.exception("Cambio di termometro")
            self.error.setText(t(str(exc)) if isinstance(exc, ValueError) else t("Cambio non eseguito"))
            self.error.show()
            return
        self.accept()
