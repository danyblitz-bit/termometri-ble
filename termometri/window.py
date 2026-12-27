from dataclasses import replace
from datetime import datetime, timedelta
import logging
import sqlite3
from time import time

from PySide6.QtCore import QDate, QSettings, Qt, QTimer, Signal
from PySide6.QtWidgets import (QApplication, QButtonGroup, QComboBox, QCalendarWidget, QDialog,
                               QDialogButtonBox,
                               QHBoxLayout, QListView, QMainWindow, QMessageBox, QPushButton,
                               QScrollArea, QSystemTrayIcon, QVBoxLayout, QWidget)

from .branding import StudioBadge
from .charts import GAP
from .discovery import Nearby, SearchPanel
from .preferences import Preferences
from .register_dialog import RegisterDialog
from .inbox import Inbox
from .language import DialogLanguage, LANGUAGES, choose, translate, t, alert_text, locale
from .protocol import comfort, heat_index, number, HISTORY_MODELS
from .radio import FRESH_SECONDS, Receiver
from .sync import Download, SensorUnavailable, Plan
from .sensor_store import Report
from .tools_menu import ToolsMenu
from .clock_queue import ClockQueue
from .cadence import comparison
from .sync_batch import HistoryBatch, SignalRecovery
from .widgets import Metric, SensorTitle, Tile, label, tone, TEAL, MUTED, INK, TEMP

TITLE = "Termometri BLE"
PICK_DAY = "Scegli data…"
PERIODS = {"Tutto": None, "15 minuti": 900, "1 ora": 3600, "24 ore": 86400,
           "7 giorni": 604800, "30 giorni": 2592000, "1 anno": 31536000,
           "3 anni": 3*31536000, "5 anni": 5*31536000}


class Window(QMainWindow,ToolsMenu):
    network_status=Signal(str,str)
    announcement = Signal(object)
    packet = Signal(object)
    status = Signal(str)
    progress = Signal(str)
    downloaded = Signal(object, object)
    backup_done = Signal(object)

    def __init__(self, archive, config: QSettings, radio=Receiver):
        super().__init__()
        self.archive = archive
        self.config = config
        self.language=config.value('language','it')
        if self.language not in LANGUAGES:self.language='it'
        choose(self.language)
        self.language_filter=DialogLanguage(self)
        QApplication.instance().installEventFilter(self.language_filter)
        self.retired = archive.register.retired()
        self.samples = {k:s for k,s in archive.last.items() if k not in self.retired}
        self.nearby = Nearby()
        self.radio_ok = False
        self.live = set()
        self.last_advert = {}
        self.preferences = {}
        self.alerts = {}
        self.out_of_range=set()
        self.tiles = {}
        self.selected = None
        self.worker = None
        self.batch = None
        self.checking = False
        self.recovery = SignalRecovery()
        self.closing = False
        self.progress.connect(self.show_progress)
        self.downloaded.connect(self.complete_download)
        self.backup_done.connect(self.show_backup_error)
        self.drawn = 0
        self.dirty = True
        self.setWindowTitle(TITLE)
        self.resize(1060, 750)
        self.setMinimumSize(855, 695)
        self.tray = QSystemTrayIcon(self.windowIcon(), self)
        self.tray.setToolTip(TITLE)
        self.tray.activated.connect(lambda _: self.bring_front())
        self.tray.messageClicked.connect(self.open_inbox)
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.show()
        self.build()
        self.set_language(self.language)
        self.clocks=ClockQueue(self)
        for sample in self.samples.values():
            self.add_tile(sample)
        if self.samples:
            key = self.config.value("selected")
            self.select(key if key in self.samples else next(iter(self.samples)))
        self.packet.connect(self.observe)
        self.start_network()
        self.status.connect(self.show_status)
        self.announcement.connect(self.hear)
        self.receiver = radio(self.announcement.emit, self.status.emit)
        self.retry.clicked.connect(self.restart_scan)
        self.receiver.start()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.timeout.connect(self.clocks.tick)
        self.timer.start(1000)
        self.tick()
        known = self.archive.synced_sensors()
        if known:
            self.begin_batch(HistoryBatch(known, automatic=True))
        self.check_timer=QTimer(self)
        self.check_timer.timeout.connect(self.check_due)
        self.check_timer.start(30_000)

    def bring_front(self):
        if self.isMinimized():
            self.showNormal()
        self.raise_()
        self.activateWindow()

    def build(self):
        base = QWidget()
        base.setObjectName("base")
        self.setCentralWidget(base)
        outer = QVBoxLayout(base)
        outer.setContentsMargins(26, 19, 26, 17)
        outer.setSpacing(15)
        top = QHBoxLayout()
        top.addWidget(label("Termometri", 27, INK, True))
        top.addStretch()
        self.state = label("Avvio Bluetooth…", 14, TEAL, True)
        self.state.setWordWrap(True)
        top.addWidget(self.state)
        self.add_sensor = QPushButton()
        self.add_sensor.clicked.connect(self.show_search)
        top.addWidget(self.add_sensor)
        self.retry = QPushButton("Riavvia scansione")
        top.addWidget(self.retry)
        self.unit = QPushButton()
        self.unit.setCheckable(True)
        self.unit.setChecked(self.config.value("unit") == "F")
        self.unit.setToolTip("Cambia unità di temperatura")
        self.unit.clicked.connect(self.change_unit)
        self.unit.setText("°F" if self.unit.isChecked() else "°C")
        top.addWidget(self.unit)
        self.inbox=QPushButton()
        self.inbox.clicked.connect(self.open_inbox)
        self.refresh_inbox()
        top.addWidget(self.inbox)
        self.build_tools(top)
        outer.addLayout(top)
        content = QHBoxLayout()
        content.setSpacing(21)
        left = QVBoxLayout()
        left.setSpacing(10)
        self.count = label("Sensori", 15, MUTED, True)
        left.addWidget(self.count)
        self.welcome = label("I tuoi termometri", 19, INK, True)
        left.addWidget(self.welcome)
        self.first_steps = label(
            "Per riconoscere un termometro, confronta i valori con il display e avvicinalo al PC. "
            "Il segnale più forte ha un valore in dBm più vicino a zero.", 14, MUTED
        )
        self.first_steps.setFixedWidth(250)
        self.first_steps.setWordWrap(True)
        left.addWidget(self.first_steps)
        scroll = QScrollArea()
        scroll.setFixedWidth(266)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        box = QWidget()
        box.setObjectName("list")
        self.device_list = QVBoxLayout(box)
        self.device_list.setContentsMargins(0, 0, 2, 0)
        self.device_list.setSpacing(10)
        self.device_list.addStretch()
        self.group = QButtonGroup(self)
        scroll.setWidget(box)
        left.addWidget(scroll, 1)
        self.clock_info=label("",13,TEAL,True)
        self.clock_info.setWordWrap(True)
        self.clock_info.setFixedWidth(252)
        left.addWidget(self.clock_info)
        hint = label("Seleziona un sensore e fai clic sul nome per modificarlo. "
                     "Premi Invio per salvare o Esc per annullare.", 13, MUTED)
        hint.setWordWrap(True)
        hint.setFixedWidth(255)
        self.rename_hint = hint
        left.addWidget(hint)
        self.studio = StudioBadge(self)
        left.addWidget(self.studio)
        content.addLayout(left)
        self.empty = SearchPanel(self)
        content.addWidget(self.empty, 1)
        self.detail = QWidget()
        detail = QVBoxLayout(self.detail)
        detail.setContentsMargins(0, 0, 0, 0)
        detail.setSpacing(8)
        row = QHBoxLayout()
        self.name = SensorTitle()
        self.name.renamed.connect(self.rename_sensor)
        row.addWidget(self.name, 1)
        self.download = QPushButton("Scarica storico")
        self.download.setToolTip("Leggi la memoria del termometro selezionato tramite Bluetooth")
        self.download.clicked.connect(self.download_history)
        row.addWidget(self.download)
        self.edit = QPushButton("Nome e avvisi")
        self.edit.setToolTip("Nome, notifiche, batteria e orologio del termometro")
        self.edit.clicked.connect(self.edit_settings)
        row.addWidget(self.edit)
        detail.addLayout(row)
        self.last = label("", 13, MUTED)
        detail.addWidget(self.last)
        self.climate=label("",14,TEAL,True)
        self.climate.setToolTip("Comfort in base all’umidità relativa · Fascia 40–60 %")
        detail.addWidget(self.climate)
        self.notice = label("", 14, TEMP, True)
        self.notice.setWordWrap(True)
        self.notice.hide()
        detail.addWidget(self.notice)
        period = QHBoxLayout()
        self.history_label=label('Storico',15,INK,True)
        period.addWidget(self.history_label)
        self.range = QComboBox()
        self.range.setView(QListView())
        self.range.addItems(list(PERIODS))
        self.range.addItem(PICK_DAY)
        self.chosen_day = None
        self.range.setAccessibleName("Periodo dei grafici e degli estremi")
        self.range.setCurrentText(self.config.value("range", "Tutto"))
        self.period = self.range.currentText()
        self.range.currentIndexChanged.connect(lambda i:self.change_range((list(PERIODS)+[PICK_DAY])[i] if 0<=i<=len(PERIODS) else self.range.currentText()))
        period.addWidget(self.range)
        period.addStretch()
        self.register_button = QPushButton("Registro")
        self.register_button.setToolTip("Vedi le copie di sicurezza o sostituisci il termometro")
        self.register_button.clicked.connect(self.open_register)
        period.addWidget(self.register_button)
        self.export = QPushButton("Esporta…")
        self.export.setToolTip("Scegli termometri, periodo e formato. Salva su disco o invia per email.")
        self.export.clicked.connect(self.share)
        period.addWidget(self.export)
        detail.addLayout(period)
        self.coverage = label("", 13, MUTED)
        self.coverage.setWordWrap(True)
        detail.addWidget(self.coverage)
        self.temperature, self.humidity = Metric(True), Metric(False)
        self.toggle_gaps(self.gaps.isChecked())
        detail.addWidget(self.temperature, 1)
        detail.addWidget(self.humidity, 1)
        content.addWidget(self.detail, 1)
        self.detail.hide()
        outer.addLayout(content, 1)
        self.footer = label("La registrazione continua anche con l’app ridotta a icona. "
                            "Chiudendola si interrompe.", 13, MUTED)
        self.footer.setWordWrap(True)
        outer.addWidget(self.footer)

    def set_language(self,mode):
        self.language=mode
        self.config.setValue("language",mode)
        choose(mode)
        self.languages[mode].setChecked(True)
        translate(self)
        self.studio.localize()
        self.refresh_search()
        self.range.blockSignals(True)
        for i,caption in enumerate(list(PERIODS)+[PICK_DAY]):
            self.range.setItemText(i,t(caption))
        self.range.blockSignals(False)
        self.refresh_inbox()
        if hasattr(self,"state_text"):self.show_status(self.state_text)
        self.dirty=True
        if self.selected:self.tick()

    def show_status(self, text):
        self.radio_ok = text == "In ascolto"
        if not self.radio_ok:
            self.nearby.items.clear()
        self.state_text=text
        self.state.setText(t(text))
        tone(self.state,TEMP if "disponibile" in text else TEAL)
        self.refresh_search()

    def show_backup_error(self, future):
        issue = future.exception()
        if issue and not self.closing:
            logging.error("Copia di sicurezza non riuscita: %s",issue)
            self.footer.setText("Copia automatica non riuscita. Apri Registro per salvare una copia.")

    def restart_scan(self):
        self.empty.clear_selection()
        self.nearby.items.clear()
        self.refresh_search()
        self.receiver.restart.set()

    def show_search(self):
        self.detail.hide()
        self.empty.show()
        self.refresh_search()
        if self.empty.rows:
            next(iter(self.empty.rows.values())).setFocus()

    def cancel_search(self):
        if self.selected in self.samples:
            self.empty.clear_selection()
            self.empty.hide()
            self.detail.show()
            self.refresh_search()

    def refresh_search(self):
        self.nearby.expire(int(time()))
        n = len(self.nearby.items)
        self.add_sensor.setText("+ " + t("Aggiungi") + (f" ({n})" if n else ""))
        self.add_sensor.setToolTip(t("Aggiungi termometri…"))
        searching = not self.empty.isHidden()
        self.add_sensor.setVisible(not searching)
        self.retry.setVisible(searching or not self.radio_ok)
        self.welcome.setVisible(not self.samples)
        self.first_steps.setVisible(not self.samples)
        self.count.setVisible(bool(self.samples))
        self.rename_hint.setVisible(bool(self.samples))
        if searching:
            self.empty.refresh()

    def hear(self, sample):
        """Soltanto il ricevitore BLE alimenta la ricerca, prima del registro."""
        key = sample.address
        if self.closing:
            return
        if key in self.samples:
            self.observe(sample)
            return
        now = int(time())
        if not isinstance(sample.rssi, int) or not -2 <= now - sample.at <= FRESH_SECONDS:
            return
        if key in self.retired:
            if key not in self.archive.last or not self.archive.register.can_restore(key, sample.model):
                self.nearby.items.pop(key, None)
                self.refresh_search()
                return
        self.nearby.record(sample, now)
        if key in self.qr_pending and key not in self.retired:
            self.add_qr(key)
        self.refresh_search()

    def restore_nearby(self, key):
        """Il segnale consente l'anteprima. Solo Ripristina riattiva il registro."""
        self.nearby.expire(int(time()))
        sensor = self.nearby.items.get(key)
        if (self.closing or sensor is None or key not in self.retired
                or key in self.samples or key not in self.archive.last):
            return False
        try:
            if not self.archive.restore(sensor):
                return False
        except sqlite3.Error:
            logging.exception("Ripristino del termometro")
            return False
        checked = self.empty.checked()
        self.retired.discard(key)
        self._activate_nearby([sensor])
        if checked:
            self.show_search()
            for other in checked:
                if other in self.empty.rows:
                    self.empty.rows[other].setChecked(True)
        return True

    def replacement_candidates(self):
        return [k for k in self.archive.register.rooms() if k in self.archive.last]

    def replace_nearby(self, previous, offered, since):
        """Ricontrolla identità e presenza dopo la scelta della stanza."""
        self.nearby.expire(int(time()))
        key = offered.address
        sample = self.nearby.items.get(key)
        if (self.closing or not sample or sample.model != offered.model
                or key in self.samples or key in self.retired):
            raise ValueError("Il termometro non è più disponibile. Ripeti la ricerca.")
        if self.device_busy:
            raise ValueError("Attendi la fine del trasferimento e riprova.")
        if previous not in self.replacement_candidates():
            raise ValueError("La stanza non è più disponibile.")
        self.archive.replace_nearby(previous, sample, since)
        self.qr_pending.discard(key)
        self.config.setValue("qr_wait", sorted(self.qr_pending))
        self.apply_change("replace", previous, key, sample)

    def enroll_nearby(self, keys):
        self.nearby.expire(int(time()))
        if (self.closing or not keys or len(set(keys)) != len(keys)
                or any(k not in self.nearby.items or k in self.samples or k in self.retired
                       for k in keys)):
            return False
        chosen = [self.nearby.items[k] for k in keys]
        try:
            self.archive.enroll(chosen)
        except sqlite3.Error:
            logging.exception("Registrazione dei termometri")
            return False
        self._activate_nearby(chosen)
        return True

    def _activate_nearby(self, chosen):
        for sensor in chosen:
            key = sensor.address
            self.qr_pending.discard(key)
            # La scelta resta valida se il segnale non è più abbastanza recente
            # per stabilire una connessione. Mostra la scheda in attesa.
            self.samples[key] = self.archive.last[key]
            self.add_tile(self.samples[key])
            if int(time()) - sensor.at <= FRESH_SECONDS:
                self.observe(sensor)
        self.config.setValue("qr_wait", sorted(self.qr_pending))
        self.select(chosen[0].address)
        for sensor in chosen:
            if sensor.model in HISTORY_MODELS:
                ready = sensor.address in self.live and int(time()) - sensor.at <= FRESH_SECONDS
                self.recovery.schedule(sensor, ready=ready)
        self.recover_if_ready()
        if self.batch is None and self.recovery.pending:
            self.footer.setText(self.recovery.message().lstrip(" ·"))

    def add_tile(self, sample):
        key = sample.address
        self.nearby.items.pop(key, None)
        tile = Tile()
        tile.clicked.connect(lambda checked=False: self.select(key))
        tile.rename_requested.connect(self.name.begin)
        self.group.addButton(tile)
        self.tiles[key] = tile
        self.preferences[key] = self.archive.settings(key)
        self.device_list.insertWidget(self.device_list.count()-1, tile)
        self.empty.hide()
        self.detail.show()

    def select(self, key):
        self.selected = key
        self.cancel_search()
        self.tiles[key].setChecked(True)
        self.config.setValue("selected", key)
        self.update_tools()
        self.dirty = True
        self.tick()

    def update_coverage(self):
        count, start, end = self.archive.summary(self.selected)
        if not count:
            text = "In attesa della prima misura."
        else:
            stamp = lambda value: datetime.fromtimestamp(value).strftime("%d/%m/%Y")
            text = f"{t('Registro')} · {count:,} {t('minuti')} · {stamp(start)} – {stamp(end)}".replace(",", ".")
            if self.temperature.plot.daily:
                text += " · "+t("Minimi e massimi giornalieri")
        self.coverage.setText(text)

    def download_history(self):
        if self.selected and self.download.isEnabled():
            self.begin_batch(HistoryBatch((self.samples[self.selected],), automatic=False))

    def recover_if_ready(self):
        if self.closing or self.batch is not None or self.device_busy:
            return
        sensor = self.recovery.take_ready()
        if sensor is not None:
            self.begin_batch(HistoryBatch((sensor,), automatic=True))

    def check_due(self):
        """Solo sensori già sincronizzati e in ascolto. Priorità ai download ordinari."""
        if self.closing or self.batch is not None or self.device_busy or QApplication.activeModalWidget():
            return
        now=int(time())
        try:
            for sensor in self.archive.synced_sensors():
                key=sensor.address
                if key in self.recovery.pending or not self.is_current(key,now):
                    continue
                if self.archive.checks.due(key,now,after_clock=self.clocks.last_attempt(sensor)):
                    self.archive.checks.attempt(key,now)
                    self.begin_batch(HistoryBatch((sensor,),automatic=True),check=True)
                    return
        except (sqlite3.Error, ValueError):
            logging.exception("Pianificazione del controllo dello storico")
            self.footer.setText("Impossibile programmare il controllo degli orari.")

    def begin_batch(self, batch, *, check=False):
        if self.closing or self.batch is not None or self.device_busy or batch.finished:
            return
        self.batch = batch
        self.checking = check
        self.update_tools()
        self.retry.setEnabled(False)
        self.footer.setToolTip("")
        self.start_next()

    def start_next(self):
        if self.closing or self.worker is not None or self.batch is None:
            return
        self.show_progress("Avvio…")
        try:
            sensor=self.batch.current
            plan=None
            if not self.checking:
                plan=Plan(*self.archive.history_position(sensor.address,int(time())))
            recent = getattr(self.receiver, "recent_device", None)
            device = recent(sensor) if recent and sensor.address in self.recovery.pending else None
            self.worker = Download(sensor, self.progress.emit, self.downloaded.emit, device=device,
                                   check=self.checking,plan=plan,on_live=self.packet.emit)
            self.worker.start()
        except (RuntimeError, ValueError, sqlite3.Error) as exc:
            self.complete_download(None, str(exc))

    def show_progress(self, text):
        if self.batch is not None and not self.closing:
            self.footer.setText(self.batch.progress(text))

    def complete_download(self, snapshot, error):
        if self.closing or self.batch is None:
            return
        self.worker = None
        batch = self.batch
        checking,self.checking=self.checking,False
        check=None
        report = None
        if not error:
            try:
                if checking:
                    check=snapshot.check
                    snapshot=snapshot.snapshot
                    if check and (check.address!=batch.current.address or
                                  check.at!=snapshot.requested_at):
                        raise ValueError("Riscontro di una sessione diversa")
                if snapshot is None and not checking:
                    report=Report(0,0,0,0)
                elif snapshot is None or snapshot.address != batch.current.address:
                    raise ValueError("Risposta di un sensore diverso")
                else:
                    sent=self.clocks.last_attempt(batch.current)
                    report = self.archive.import_snapshot(snapshot,check=check,clock_set_at=sent)
            except (sqlite3.Error, ValueError) as exc:
                logging.exception("Importazione storico")
                error = str(exc)
        if checking:
            code=batch.current.code
        elif isinstance(error, SensorUnavailable) and batch.current.address not in self.retired:
            self.recovery.unavailable(batch.current, batch.automatic)
        else:
            self.recovery.resolved(batch.current.address)
        text = batch.record(report, str(error or ""), self.recovery.pending)
        if checking:
            text=f"{code} · Controllo orario non conclusivo · Nuovo tentativo più tardi"
            if not error and check:
                text=f"{code} · "+comparison(self.archive.checks.recent(check.address))
        self.footer.setText(text + self.recovery.message())
        self.footer.setToolTip(batch.details())
        if batch.finished:
            self.batch = None
            self.update_tools()
            self.retry.setEnabled(True)
            QTimer.singleShot(0, self.recover_if_ready)
        else:
            QTimer.singleShot(0, self.start_next)
        if report is not None and snapshot is not None and snapshot.address == self.selected:
            if not batch.automatic:
                self.range.setCurrentIndex(0)
            self.dirty = True
            self.tick()

    def rename_sensor(self, key, alias):
        updated = replace(self.preferences[key], alias=alias)
        if self.save_settings(key, updated):
            self.tick()

    def open_register(self):
        key = self.selected
        dialog = RegisterDialog(self,self.archive,key,self.batch is None and not self.device_busy)
        if not dialog.exec() or not dialog.action:
            return
        if self.batch is not None or self.device_busy:
            QMessageBox.information(self,"Registro","Attendi la fine del download e riprova.")
            return
        action, new, since = dialog.action
        try:
            if action == "replace":
                self.archive.register.replace(key,new,since)
            else:
                new = self.archive.register.undo(key)
        except (ValueError,sqlite3.Error) as exc:
            QMessageBox.warning(self,"Cambio non eseguito",str(exc))
            return
        self.apply_change(action, key, new)

    def apply_change(self, action, key, new, discovered=None):
        self.retired = self.archive.register.retired()
        self.archive.refresh_views()
        if action == "replace":
            self.recovery.resolved(key)
            self.nearby.items.pop(key, None)
            self.last_advert.pop(key, None)
            self.out_of_range.discard(key)
            if self.batch is not None:
                self.batch.skip_pending(key)
        self.live.difference_update(self.retired)
        for address in self.retired.intersection(self.tiles):
            tile = self.tiles.pop(address)
            self.group.removeButton(tile)
            self.device_list.removeWidget(tile)
            tile.hide()
            tile.deleteLater()
            self.samples.pop(address,None)
            self.alerts.pop(address,None)
        for address,sample in self.archive.last.items():
            if address in self.retired:
                continue
            if address not in self.tiles:
                self.samples[address]=sample
                self.add_tile(sample)
            self.preferences[address]=self.archive.settings(address)
        # Annullando un cambio da un sensore archiviato, quello torna archiviato.
        if new in self.retired:
            new = key
        self.select(new)
        self.set_sources(self.sources)
        if discovered is not None and int(time()) - discovered.at <= FRESH_SECONDS:
            self.observe(discovered)
        else:
            # Ricalcola gli avvisi del sensore che ha cambiato profilo, anche dopo Annulla.
            affected = new if action == "replace" else key
            self.alerts.pop(affected, None)
            if self.is_current(affected, int(time())):
                self.evaluate(self.samples[affected])
            self.tick()
        if action=="replace" and self.clocks.pending(self.archive.last[key]):
            self.clocks.cancel(self.archive.last[key])
        if action != "replace":
            if new != key and any(s.address == new for s in self.archive.synced_sensors()):
                self.recovery.schedule(self.samples[new], ready=False)
            return
        if self.samples[new].model not in HISTORY_MODELS:
            self.footer.setText("Cambio registrato · Raccolta in diretta")
            return
        self.recovery.schedule(self.samples[new], ready=self.is_current(new, int(time())))
        self.recover_if_ready()
        if self.batch is None:
            self.footer.setText("Cambio registrato"+self.recovery.message())

    def save_settings(self, key, settings):
        try:
            self.archive.save(key, settings)
        except sqlite3.Error as exc:
            QMessageBox.warning(self, "Salvataggio non riuscito", str(exc))
            return False
        self.preferences[key] = settings
        self.out_of_range.discard(key)
        return True

    def edit_settings(self):
        key = self.selected
        dialog = Preferences(self, self.samples[key], self.preferences[key])
        saved=dialog.exec()
        dialog.deleteLater()
        if saved and self.save_settings(key, dialog.value):
            if dialog.clock_change:
                if dialog.pending:self.clocks.cancel(self.samples[key])
                else:self.clocks.request(self.samples[key])
            if self.is_current(key, int(time())):
                self.evaluate(self.samples[key])
            self.tick()

    def change_unit(self):
        unit = "F" if self.unit.isChecked() else "C"
        self.config.setValue("unit", unit)
        self.unit.setText("°" + unit)
        self.dirty = True
        self.tick()

    def change_range(self, value):
        if value == PICK_DAY:
            dialog = QDialog(self)
            dialog.setWindowTitle("Giorno da visualizzare")
            layout = QVBoxLayout(dialog)
            calendar = QCalendarWidget()
            calendar.setLocale(locale())
            calendar.setMinimumWidth(340)
            calendar.setMaximumDate(QDate.currentDate())
            if self.chosen_day:
                calendar.setSelectedDate(self.chosen_day)
            calendar.activated.connect(lambda _: dialog.accept())
            layout.addWidget(calendar)
            buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
            buttons.button(QDialogButtonBox.Cancel).setText("Annulla")
            buttons.accepted.connect(dialog.accept)
            buttons.rejected.connect(dialog.reject)
            layout.addWidget(buttons)
            if dialog.exec():
                self.chosen_day = calendar.selectedDate()
                value = self.chosen_day.toString("dd/MM/yyyy")
                if self.range.count() == len(PERIODS)+1:
                    self.range.addItem(value)
                else:
                    self.range.setItemText(self.range.count()-1, value)
            else:
                value = self.period
            self.range.setCurrentText(t(value))
            return
        self.period = value
        if value in PERIODS:
            self.config.setValue("range", value)
        self.dirty = True
        self.tick()

    def refresh_inbox(self):
        count=self.archive.notices.unread()
        self.inbox.setText(t("Messaggi")+(f" ({count})" if count else ""))

    def open_inbox(self):
        self.bring_front()
        dialog=Inbox(self)
        dialog.exec()
        dialog.deleteLater()

    def evaluate(self, sample, *,offline=False):
        key=sample.address
        pref=self.preferences[key]
        try:
            issues,fresh=self.archive.notices.update(sample,pref,self.unit.isChecked(),offline=offline,
                                                     now=int(time()) if offline else None)
        except sqlite3.Error:
            logging.exception("Registro avvisi")
            self.footer.setText("Salvataggio dell’avviso non riuscito.")
            return
        self.alerts[key]=list(issues.values())
        if fresh:
            self.refresh_inbox()
            self.tray.showMessage(pref.alias or f"{sample.model} · {sample.code}",
                                  "\n".join(alert_text(v) for v in fresh), QSystemTrayIcon.Warning)
            if pref.sound and self.tray.isVisible():
                QApplication.beep()

    def observe(self, sample):
        if self.closing:
            return
        key = sample.address
        if key in self.retired:
            return
        if sample.radio_time and (int(time()) - sample.at > FRESH_SECONDS or
                                  (key in self.live and sample.at < self.samples[key].at)):
            # Il record può completare un minuto passato. Non è un rientro,
            # non modifica gli avvisi e non sostituisce la lettura in diretta.
            try:
                if self.archive.append(sample, backfill=True) and key == self.selected:
                    self.dirty = True
            except sqlite3.Error:
                logging.exception("Salvataggio annuncio in ritardo")
                self.footer.setText("Errore di salvataggio. Alcune misure mancano nello storico.")
            return
        if isinstance(sample.rssi, int) and sample.model in HISTORY_MODELS:
            previous = self.last_advert.get(key) if key in self.live else None
            if previous is None or sample.at > previous.at:
                self.last_advert[key] = sample
                try:
                    self.recovery.on_return(sample, previous, self.batch, self.archive.synced_sensors)
                except sqlite3.Error:
                    logging.exception("Verifica del recupero dello storico")
                self.recovery.observe(sample)
                self.recover_if_ready()
        if key in self.live and (sample.at < self.samples[key].at or
                (sample.at == self.samples[key].at and
                 (sample.celsius,sample.humidity,sample.battery) ==
                 (self.samples[key].celsius,self.samples[key].humidity,self.samples[key].battery))):
            return
        self.samples[key] = sample
        self.live.add(key)
        if key not in self.tiles:
            self.add_tile(sample)
            if key in self.sources:
                self.save_settings(key,replace(self.preferences[key],alias=self.sources[key].label))
        try:
            if self.archive.append(sample) and key == self.selected:
                self.dirty = True
        except sqlite3.Error:
            logging.exception("Scrittura archivio")
            self.footer.setText("Errore di salvataggio. Alcune misure mancano nello storico.")
        self.out_of_range.discard(key)
        self.evaluate(sample)
        if key in self.qr_pending:
            self.add_qr(key)
        if not self.selected:
            self.select(key)
        else:
            self.tick()

    def is_current(self, key, now):
        return key in self.live and 0 <= now-self.samples[key].at <= GAP

    def tick(self):
        self.refresh_search()
        now = int(time())
        fahr = self.unit.isChecked()
        active = 0
        for key, s in self.samples.items():
            current = self.is_current(key, now)
            if current:
                active += 1
                state = "Appena ricevuto" if now == s.at else f"Ricevuto {now-s.at} s fa"
            else:
                state = "In attesa" if key not in self.live else "Segnale assente"
            if not current and key in self.live and key not in self.out_of_range:
                self.out_of_range.add(key)
                if self.preferences[key].disconnected:self.evaluate(s,offline=True)
            issues=self.alerts.get(key,())
            if "Batteria scarica" in issues:
                state="Batteria scarica · "+("in linea" if current else "ultimo dato")
            self.tiles[key].update_value(s, self.preferences[key].alias, state, fahr,
                                         current and issues and "Batteria scarica" not in issues)
        self.count.setText(f"{t('Sensori attivi')}   {active} / {len(self.tiles)}")
        key = self.selected
        if not key:
            return
        s = self.samples[key]
        self.name.display(s, self.preferences[key].alias)
        current = self.is_current(key, now)
        stamp = datetime.fromtimestamp(s.at).strftime("%d/%m/%Y   %H:%M:%S")
        battery = {0: "bassa", 1: "media", 2: "alta"}.get(s.battery, "n.d.")
        signal=f"{s.rssi} dBm" if isinstance(s.rssi,int) else s.rssi
        self.last.setText(f"{t('Ultima lettura')}   {stamp}     ·     {t('Batteria')} {t(battery)}     ·     {signal}")
        hi=heat_index(s.celsius,s.humidity)
        value=number(hi,fahr)+" "+self.unit.text() if hi is not None else "n.d."
        self.climate.setText(f"{t('Indice di calore')}  {value}     ·     {t('Ambiente')}  {t(comfort(s.humidity))}")
        message = ("   ".join(alert_text(v) for v in self.alerts.get(key, ())) if current else
                   t("Nessun segnale recente. Valori dell’ultima lettura."))
        if not current and 'Batteria scarica' in self.alerts.get(key,()):message+=' '+t('Batteria scarica')+'.'
        self.notice.setVisible(bool(message))
        self.notice.setText(message)
        if self.dirty or now-self.drawn >= 15:
            span = PERIODS.get(self.period)
            end = now
            try:
                if self.period not in PERIODS and self.chosen_day:
                    midnight = datetime.combine(self.chosen_day.toPython(), datetime.min.time())
                    start = int(midnight.timestamp())
                    end = int((midnight + timedelta(days=1)).timestamp()) - 1
                else:
                    start = now-span if span else min(now-900, self.archive.first(key) or now)
                rows = self.archive.plot_rows(key, start, end)
            except sqlite3.Error:
                start, end = now-900, now
                logging.exception("Lettura archivio")
                rows = []
                self.footer.setText("Impossibile leggere lo storico.")
            for metric in (self.temperature, self.humidity):
                metric.refresh(s, rows, start, end, fahr)
            self.update_coverage()
            self.dirty = False
            self.drawn = now

    def closeEvent(self, event):
        QApplication.instance().removeEventFilter(self.language_filter)
        self.closing = True
        if hasattr(self,'updates'):self.updates.stop()
        self.clocks.close()
        self.check_timer.stop()
        self.recovery.pending.clear()
        self.name.finish()
        self.timer.stop()
        if self.worker:
            self.worker.close()
            self.worker = None
        self.batch = None
        for listener in self.listeners.values():listener.stop.set()
        self.receiver.close()
        self.tray.hide()
        super().closeEvent(event)
