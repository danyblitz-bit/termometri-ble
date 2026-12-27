"""Operazioni esplicite sul registro della stanza e copie dell'intero archivio."""

from datetime import datetime
import math
import sqlite3
from pathlib import Path

from PySide6.QtCore import QDateTime, Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDateTimeEdit,
    QDialog,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QListView,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QAbstractItemView,
    QHeaderView,
    QVBoxLayout,
)

from .backups import backup_database
from .cadence import comparison, bounds
from .verified import END
from .widgets import label, MUTED, TEAL
from .language import locale, t


def stamp(at):
    return datetime.fromtimestamp(at).strftime("%d/%m/%Y %H:%M")


class TimingDialog(QDialog):
    """Mostra gli intervalli effettivamente confrontabili e la verifica indipendente."""

    def __init__(self, parent, archive, key):
        super().__init__(parent)
        self.setWindowTitle("Orari dello storico")
        self.resize(810, 625)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)
        sensor = archive.last[key]
        layout.addWidget(
            label(archive.settings(key).alias or f"{sensor.model} · {sensor.code}", 20, TEAL, True)
        )
        recent = archive.checks.recent(key)
        self.direct = label(comparison(recent), 16, TEAL, True)
        self.direct.setWordWrap(True)
        layout.addWidget(self.direct)
        if recent:
            check = recent[0]
            low, high = bounds(check)
            begin = (check.second + low) % 60
            end = (check.second + high) % 60
            # Non arrotondare i due limiti verso l'interno.
            begin = math.floor(begin * 100) / 100
            end = math.ceil(end * 100) / 100
            text = (
                f"{stamp(check.edges[-1][1])} · {len(check.edges)} avanzamenti · "
                f"fra i secondi {begin:05.2f} e {end:05.2f}"
            ).replace(".", ",")
            if len(recent) > 1:
                text += f" · Prima {recent[1].second:02d} s"
            self.direct.setToolTip(text)
            detail = label(text, 13, MUTED)
            detail.setWordWrap(True)
            layout.addWidget(detail)
        explanation = label(
            "Il controllo diretto misura quando una nuova voce è leggibile via Bluetooth. "
            "Si ripete ogni 12 ore per questo termometro quando l’app è aperta e il segnale è presente.",
            13,
            MUTED,
        )
        explanation.setWordWrap(True)
        layout.addWidget(explanation)
        layout.addWidget(label("Orari usati nel grafico e nel CSV", 16, TEAL, True))
        note = label(
            "Il secondo verificato vale dal primo aggiornamento osservato. "
            "Le stime riguardano solo lo storico precedente alla prima verifica. "
            "I punti ricevuti in diretta mantengono il proprio orario.",
            13,
            MUTED,
        )
        note.setWordWrap(True)
        layout.addWidget(note)
        records = [
            (
                address,
                first,
                last,
                second,
                f"Stima · {matched}/{checked}" if second is not None else "Solo minuto",
            )
            for address, first, last, second, matched, checked, _ in archive.timing_windows(key)
        ]
        for address, first, stop, second in archive.verified_windows(key):
            records.append(
                (address, first, None if stop == END else stop - 60, second, "Verificato")
            )
        records.sort(key=lambda row: row[1], reverse=True)
        if records:
            table = QTableWidget(len(records), 5)
            table.setAccessibleName("Orari per intervallo")
            table.setHorizontalHeaderLabels(
                ["Sensore", "Primo minuto", "Ultimo minuto", "Secondo", "Metodo"]
            )
            table.setEditTriggers(QAbstractItemView.NoEditTriggers)
            table.setSelectionMode(QAbstractItemView.NoSelection)
            table.verticalHeader().hide()
            table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
            for i, (address, first, last, second, method) in enumerate(records):
                values = (
                    archive.last[address].code,
                    stamp(first),
                    stamp(last) if last is not None else "In corso",
                    f"{second:02d} s" if second is not None else "—",
                    method,
                )
                for j, value in enumerate(values):
                    cell = QTableWidgetItem(value)
                    cell.setTextAlignment(Qt.AlignCenter)
                    if j == 3 and second is not None:
                        cell.setForeground(Qt.darkCyan)
                    table.setItem(i, j, cell)
            layout.addWidget(table, 1)
            info = label(
                "Per le stime il rapporto indica quante coppie di temperatura e umidità coincidono "
                "nel controllo. I periodi privi di riscontri restano al minuto.",
                13,
                MUTED,
            )
            info.setWordWrap(True)
            layout.addWidget(info)
        else:
            layout.addWidget(label("Nessuna sovrapposizione disponibile per la verifica."))
        close = QPushButton("Chiudi")
        close.clicked.connect(self.accept)
        layout.addWidget(close, 0, Qt.AlignRight)


class RegisterDialog(QDialog):
    def __init__(self, parent, archive, key, can_edit):
        super().__init__(parent)
        self.archive = archive
        self.key = key
        self.action = None
        self.setWindowTitle("Registro storico")
        self.setMinimumWidth(530)
        form = QVBoxLayout(self)
        form.setContentsMargins(24, 22, 24, 20)
        form.setSpacing(12)
        form.addWidget(label(self.describe(key), 20, TEAL, True))
        count, start, end = archive.summary(key)
        if count:
            form.addWidget(
                label(f"{count:,} minuti  ·  {stamp(start)} – {stamp(end)}".replace(",", "."))
            )
        self.periods = archive.register.periods(key)
        for part in self.periods:
            s = archive.last[part.address]
            begin = stamp(part.start) if part.start else "inizio"
            finish = stamp(part.end) if part.end < 2**63 - 1 else "oggi"
            form.addWidget(label(f"{s.model}  ·  {s.code}     {begin}  →  {finish}", 13, MUTED))
        info = label(
            "Ogni minuto conserva le letture ricevute e le loro variazioni. "
            "Orari verificati e stime precedenti sono indicati in Orari per intervallo.",
            13,
            MUTED,
        )
        info.setWordWrap(True)
        form.addWidget(info)
        self.timing_button = QPushButton("Orari per intervallo")
        self.timing_button.clicked.connect(lambda: TimingDialog(self, archive, key).exec())
        timing=QHBoxLayout()
        timing.addWidget(self.timing_button)
        since=archive.visible_from(key)
        reset=QPushButton("Ripristina tutto lo storico" if since else "Azzera vista…")
        reset.setEnabled(can_edit and bool(since or count))
        reset.clicked.connect(self.reset_view)
        timing.addWidget(reset)
        form.addLayout(timing)
        if since:form.addWidget(label("Visibile da "+stamp(since),13,MUTED))
        form.addWidget(label("Copie di sicurezza", 16, TEAL, True))
        files = (
            list(archive.backup_location.glob("registro-*.sqlite3"))
            if archive.backup_location
            else []
        )
        latest = max((p.stat().st_mtime for p in files), default=None)
        form.addWidget(
            label(
                "Ultima copia automatica · " + stamp(latest)
                if latest
                else "Nessuna copia automatica disponibile",
                13,
                MUTED,
            )
        )
        save = QPushButton("Salva una copia di tutti i registri…")
        save.setEnabled(bool(archive.path))
        save.clicked.connect(self.save_copy)
        form.addWidget(save)
        form.addWidget(label("Cambio di termometro", 16, TEAL, True))
        text = (
            "Seleziona il sostituto e il primo minuto di utilizzo nella stanza. "
            "Prima di quel minuto vedrai il vecchio termometro, da quel momento il nuovo. "
            "Le misure originali restano salvate."
        )
        hint = label(
            text if can_edit else "Attendi la fine del download prima di cambiare termometro.",
            13,
            MUTED,
        )
        hint.setWordWrap(True)
        form.addWidget(hint)
        rows = QFormLayout()
        self.target = QComboBox()
        self.target.setView(QListView())
        self.target.addItem("Seleziona un altro termometro…", None)
        for candidate in archive.register.candidates(key):
            self.target.addItem(self.describe(candidate), candidate)
        self.target.setEnabled(can_edit and self.target.count() > 1)
        self.since = QDateTimeEdit(QDateTime.currentDateTime())
        self.since.setDisplayFormat("dd/MM/yyyy  HH:mm")
        self.since.setLocale(locale())
        self.since.setCalendarPopup(True)
        self.since.setEnabled(self.target.isEnabled())
        rows.addRow("&Nuovo termometro", self.target)
        rows.addRow("&A partire dal", self.since)
        form.addLayout(rows)
        if self.target.count() == 1:
            form.addWidget(
                label("Usa + Aggiungi e scegli Sostituisci dalla ricerca Bluetooth.", 13, MUTED)
            )
        buttons = QHBoxLayout()
        if len(self.periods) > 1:
            undo = QPushButton("Annulla ultimo cambio")
            undo.setEnabled(can_edit)
            undo.clicked.connect(self.undo)
            buttons.addWidget(undo)
        buttons.addStretch()
        close = QPushButton("Chiudi")
        close.setDefault(True)
        close.clicked.connect(self.reject)
        buttons.addWidget(close)
        self.confirm = QPushButton("Sostituisci…")
        self.confirm.setEnabled(False)
        self.target.currentIndexChanged.connect(
            lambda i: self.confirm.setEnabled(can_edit and i > 0)
        )
        self.confirm.clicked.connect(self.replace)
        buttons.addWidget(self.confirm)
        form.addLayout(buttons)

    def reset_view(self):
        if self.archive.visible_from(self.key):
            since=0
        else:
            if QMessageBox.question(self,"Azzera vista",
                    "Mostrare solo i dati da questo minuto in poi, anche nelle esportazioni? Le misure precedenti restano archiviate e potrai ripristinarle qui.",
                    QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
            since=int(datetime.now().timestamp())//60*60
        try:self.archive.set_visible_from(self.key,since)
        except (ValueError,sqlite3.Error) as exc:
            QMessageBox.warning(self,"Registro",str(exc))
            return
        self.parent().dirty=True
        self.parent().tick()
        self.reject()

    def describe(self, key):
        s = self.archive.last[key]
        name = self.archive.settings(key).alias
        return f"{name} · {s.model} · {s.code}" if name else f"{s.model} · {s.code}"

    def replace(self):
        new = self.target.currentData()
        if not new:
            return
        at = self.since.dateTime().toSecsSinceEpoch() // 60 * 60
        ask = QMessageBox(self)
        ask.setTextFormat(Qt.PlainText)
        ask.setWindowTitle("Conferma sostituzione")
        ask.setText(
            f"Continuare il registro di {self.describe(self.key)} con "
            f"{self.describe(new)} dal {stamp(at)}?\n\n"
            "Il nuovo userà il nome, le soglie, gli avvisi e lo storico della stanza. "
            "Se annulli il cambio, il sostituto ritroverà le sue impostazioni."
        )
        accept = ask.addButton(t("Continua il registro"), QMessageBox.AcceptRole)
        cancel = ask.addButton(t("Annulla"), QMessageBox.RejectRole)
        ask.setDefaultButton(cancel)
        ask.exec()
        if ask.clickedButton() is accept:
            self.action = ("replace", new, at)
            self.accept()

    def undo(self):
        self.action = ("undo", None, None)
        self.accept()

    def save_copy(self):
        name = f"Termometri-{datetime.now():%Y-%m-%d-%H%M%S}.sqlite3"
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Salva una nuova copia completa",
            str(Path.home() / "Documents" / name),
            "SQLite (*.sqlite3)",
        )
        if not path:
            return
        try:
            backup_database(self.archive.path, path)
        except (ValueError, OSError, sqlite3.Error) as exc:
            QMessageBox.warning(self, "Copia non salvata", str(exc))
        else:
            QMessageBox.information(
                self, "Copia verificata", "Copia completa salvata e verificata."
            )
