"""Comandi accessori della finestra e ciclo di vita delle sorgenti di rete."""

import logging
from PySide6.QtGui import QActionGroup
from PySide6.QtWidgets import QApplication, QMenu, QPushButton
from . import themes
from .language import LANGUAGES
from .protocol import HISTORY_MODELS
from .source_dialogs import NetworkDialog, QRDialog, sources, save_sources
from .export_dialog import ExportDialog
from .import_dialog import ImportDialog
from .wireless import Listener


class ToolsMenu:
    def build_tools(self, top):
        self.device_busy = False
        self.qr_pending = set(self.config.value("qr_wait", [], type=list))
        self.listeners = {}
        self.network_info = {}
        self.sources = {}
        self.network_status.connect(self.network_update)
        self.tools = QPushButton("Strumenti  ")
        menu = QMenu(self.tools)
        self.search_action = menu.addAction("Aggiungi termometri…", self.show_search)
        menu.addAction("Gestisci termometri…", self.devices)
        menu.addAction("Aggiungi da QR…", self.scan_qr)
        menu.addAction("Importa da TempPro Sensor…", self.import_temppro)
        if self.config.value("network", "[]") != "[]":
            menu.addAction("Sorgenti locali già configurate…", self.manage_sources)
        menu.addSeparator()
        self.gaps = menu.addAction("Interpola i vuoti fino a un’ora")
        self.gaps.setCheckable(True)
        self.gaps.setChecked(self.config.value("interpolate", False, type=bool))
        self.gaps.toggled.connect(self.toggle_gaps)
        submenu = menu.addMenu("Tema")
        group = QActionGroup(submenu)
        self.themes = {}
        self.mode = self.config.value("theme", "Automatico")
        if self.mode not in themes.MODES:
            self.mode = "Automatico"
        for mode in themes.MODES:
            action = submenu.addAction(mode)
            group.addAction(action)
            action.setCheckable(True)
            action.setChecked(self.mode == mode)
            action.triggered.connect(lambda checked, m=mode: self.set_theme(m))
            self.themes[mode] = action
        language_menu = menu.addMenu("Lingua")
        lang_group = QActionGroup(language_menu)
        self.languages = {}
        for code, caption in LANGUAGES.items():
            action = language_menu.addAction(caption)
            action.setCheckable(True)
            lang_group.addAction(action)
            action.triggered.connect(lambda checked, k=code: self.set_language(k))
            self.languages[code] = action
        menu.addSeparator()
        menu.addAction("Guida e informazioni…", self.show_help)
        themes.apply(self.mode)
        QApplication.instance().styleHints().colorSchemeChanged.connect(self.follow_system)
        self.tools.setMenu(menu)
        top.addWidget(self.tools)

    def set_theme(self, mode):
        self.mode = mode
        self.config.setValue("theme", mode)
        themes.apply(mode)

    def follow_system(self, scheme):
        if not self.closing and self.mode == "Automatico":
            themes.apply(self.mode)

    def toggle_gaps(self, visible):
        self.config.setValue("interpolate", visible)
        for card in (self.temperature, self.humidity):
            card.plot.interpolate_gaps = visible
            card.plot.update()

    def update_tools(self):
        sample = self.samples.get(self.selected)
        free = self.batch is None and not self.device_busy
        self.download.setEnabled(bool(sample and sample.model in HISTORY_MODELS and free))

    def show_help(self):
        from .support import HelpDialog

        d = HelpDialog(self)
        d.exec()
        d.deleteLater()

    def devices(self):
        from .device_list import Devices

        d = Devices(self)
        d.exec()
        d.deleteLater()

    def set_archived(self, key, hide):
        if self.batch or self.device_busy:
            return False
        if key not in self.archive.last:
            return False
        self.archive.register.archive_sensor(key, hide)
        self.retired = self.archive.register.retired()
        if hide and key in self.tiles:
            if self.selected == key:
                self.name.finish()
            self.recovery.resolved(key)
            self.live.discard(key)
            self.alerts.pop(key, None)
            self.out_of_range.discard(key)
            tile = self.tiles.pop(key)
            self.group.removeButton(tile)
            self.device_list.removeWidget(tile)
            tile.hide()
            tile.deleteLater()
            sensor = self.samples.pop(key)
            if self.clocks.pending(sensor):
                self.clocks.cancel(sensor)
            if self.selected == key:
                self.selected = None
                if self.samples:
                    self.select(next(iter(self.samples)))
                else:
                    self.detail.hide()
                    self.empty.show()
                    self.config.remove("selected")
        elif not hide and key not in self.retired and key not in self.tiles:
            sensor = self.archive.last[key]
            self.samples[key] = sensor
            self.add_tile(sensor)
            self.select(key)
            if any(s.address == key for s in self.archive.synced_sensors()):
                self.recovery.unavailable(sensor, True)
        self.set_sources(self.sources)
        self.update_tools()
        self.tick()
        return True

    def import_temppro(self):
        dialog = ImportDialog(self)
        dialog.exec()
        dialog.deleteLater()

    def share(self):
        dialog = ExportDialog(self)
        dialog.exec()
        dialog.deleteLater()

    def scan_qr(self):
        dialog = QRDialog(self)
        if dialog.exec():
            self.add_qr(dialog.key)
        dialog.deleteLater()

    def add_qr(self, key):
        if key in self.retired:
            self.footer.setText(
                "Termometro archiviato o sostituito. Apri Gestisci termometri o Registro."
            )
            return
        if key in self.nearby.items and self.enroll_nearby([key]):
            return
        if key not in self.samples:
            self.qr_pending.add(key)
            self.footer.setText(f"QR acquisito · Attendo il segnale di {key[-5:].replace(':', '')}")
        else:
            self.qr_pending.discard(key)
            self.select(key)
            sensor = self.samples[key]
            self.footer.setText(f"QR riconosciuto · {sensor.code}")
            if (
                sensor.model in HISTORY_MODELS
                and key not in self.recovery.pending
                and not (self.batch and any(s.address == key for s in self.batch.sensors))
                and not any(s.address == key for s in self.archive.synced_sensors())
            ):
                self.recovery.unavailable(sensor, True)
                self.recovery.observe(sensor)
                self.recover_if_ready()
        self.config.setValue("qr_wait", sorted(self.qr_pending))

    def start_network(self):
        try:
            self.set_sources(sources(self.config))
        except (ValueError, TypeError):
            logging.warning("Impostazioni Wi-Fi non valide")
            self.footer.setText("Controlla le sorgenti in Strumenti → Sensori Wi-Fi.")

    def manage_sources(self):
        dialog = NetworkDialog(self)
        if dialog.exec():
            save_sources(self.config, dialog.items)
            self.set_sources(dialog.items)
        dialog.deleteLater()

    def set_sources(self, items):
        self.sources = items
        for key, listener in list(self.listeners.items()):
            if items.get(key) != listener.source or key in self.retired:
                listener.stop.set()
                del self.listeners[key]
                self.network_info.pop(key, None)
                self.live.discard(key)
        for key, src in items.items():
            if key not in self.listeners and key not in self.retired:
                listener = Listener(
                    src, self.packet.emit, lambda msg, k=key: self.network_status.emit(k, msg)
                )
                self.listeners[key] = listener
                self.network_info[key] = "Connessione…"
                listener.start()

    def network_update(self, key, text):
        if key in self.listeners:
            self.network_info[key] = text
