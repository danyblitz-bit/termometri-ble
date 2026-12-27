"""Verifica di avvio in un registro temporaneo, senza connessioni GATT."""

import json
import os
from pathlib import Path
import sys
import tempfile
from threading import Event
from time import monotonic, sleep, time
import traceback


def run(radio=False):
    directory = Path(os.environ["LOCALAPPDATA"]) / "Termometri BLE"
    directory.mkdir(exist_ok=True, parents=True)
    evidence = {"ok": False, "frozen": bool(getattr(sys, "frozen", False))}
    try:
        verify(evidence, radio)
        evidence["ok"] = True
    except Exception:
        evidence["error"] = traceback.format_exc()
    (directory / "verifica-avvio.json").write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    return 0 if evidence["ok"] else 1


def verify(evidence, radio):
    from contextlib import closing
    from PySide6.QtCore import QSettings, Qt
    from PySide6.QtWidgets import QApplication
    import cv2
    from bleak.backends.winrt.client import BleakClientWinRT
    from bleak.backends.winrt.scanner import BleakScannerWinRT
    from winrt.windows.devices.bluetooth import BluetoothLEDevice
    import paho.mqtt.client
    import ssl

    from .app import app_icon
    from .updates import public_key, VERSION
    from .update_ui import UpdateController

    evidence["version"] = VERSION
    if public_key().key_size < 2048 or not UpdateController:
        raise ValueError("Verifica del modulo aggiornamenti non riuscita.")
    evidence["updater"] = True
    from .support import LocalManual
    from .archive import Archive
    from .protocol import Sample
    from .radio import Receiver
    from .qr import image
    from .widgets import STYLE
    from .window import Window

    evidence["winrt"] = all((BleakClientWinRT, BleakScannerWinRT, BluetoothLEDevice))
    evidence["network"] = bool(paho.mqtt.client.Client and ssl.OPENSSL_VERSION)
    base = Path(__file__).resolve().parents[1]
    if evidence["frozen"]:
        for name in (
            "README.md",
            "GUIDA.md",
            "VERIFICA_FUNZIONI.md",
            "LICENSES/NOTICE.txt",
            "LICENSES/Qt/LGPL-3.0-only.txt",
            "LICENSES/Qt/GPL-3.0-only.txt",
        ):
            if not (base / name).is_file():
                raise FileNotFoundError(name)
        evidence["docs"] = True
    mac = "00:00:00:00:AB:CD"
    code = cv2.QRCodeEncoder_create().encode(mac)
    if image(cv2.resize(code, (350, 350), interpolation=cv2.INTER_NEAREST)) != mac:
        raise ValueError("QR non decodificato")
    evidence["qr"] = True

    class Offline:
        def __init__(self, *args):
            self.restart = Event()

        def start(self):
            pass

        def close(self):
            pass

    app = QApplication.instance() or QApplication([sys.argv[0]])
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    app.setWindowIcon(app_icon())
    manual = LocalManual(None)
    if "Nome e avvisi" not in manual.browser.toPlainText():
        raise ValueError("Guida incorporata non disponibile")
    manual.close()
    evidence["manual"] = True
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "test.sqlite3"
        with closing(Archive(path)) as db:
            settings = QSettings(str(Path(temp) / "test.ini"), QSettings.IniFormat)
            window = Window(db, settings, Receiver if radio else Offline)
            try:
                window.setAttribute(Qt.WA_DontShowOnScreen, True)
                window.show()
                if radio:
                    deadline = monotonic() + 65
                    while not window.nearby.items and monotonic() < deadline:
                        app.processEvents()
                        sleep(0.04)
                    evidence["ble_received"] = len(window.nearby.items)
                    if not window.nearby.items:
                        raise RuntimeError("Nessuna lettura BLE entro 65 secondi")
                    evidence["winrt_timestamp"] = any(
                        s.radio_time for s in window.nearby.items.values()
                    )
                    if not evidence["winrt_timestamp"]:
                        raise RuntimeError("Manca l’orario di ricezione Bluetooth di Windows")
                else:
                    window.hear(Sample(mac, "TP351S", int(time()), 21.3, 52, 2, -63))
                if db.last or not window.empty.rows or window.empty.add.isEnabled():
                    raise RuntimeError("Ricerca Bluetooth senza selezione non valida")
                next(iter(window.empty.rows.values())).click()
                # Prova il comando reale mantenendo la coda GATT sospesa.
                window.device_busy = True
                window.empty.add.click()
                if not window.selected or window.worker is not None:
                    raise RuntimeError("Selezione Bluetooth non riuscita")
                evidence["discovery"] = True
                # Riproduce l'annuncio nel solo registro temporaneo.
                from dataclasses import replace
                key = window.selected
                sample = window.samples[key]
                window.rename_sensor(key, "Prova BLE")
                window.device_busy = False
                if not window.set_archived(key, True):
                    raise RuntimeError("Rimozione di prova non riuscita")
                window.device_busy = True
                window.hear(replace(sample, at=int(time())))
                saved = window.empty.restores.get(key)
                if not saved or saved.title.text() != "Prova BLE":
                    raise RuntimeError("Termometro rimosso non riconosciuto")
                saved.restore.click()
                if (window.selected != key or window.preferences[key].alias != "Prova BLE"
                        or window.worker is not None or db.summary(key)[0] < 1):
                    raise RuntimeError("Ripristino del termometro non riuscito")
                evidence["restore"] = True
                # Il secondo sensore è sintetico e il registro è temporaneo.
                # Nessuna connessione viene avviata durante questa prova.
                from .replacement import ReplacementDialog
                from .archive import Settings
                from PySide6.QtCore import QDateTime
                window.recovery.resolved(key)
                old = Sample("00:00:00:00:FE:01", "TP349", int(time())-240, 20.1, 53, 2, -60)
                new = replace(old, address="00:00:00:00:FE:02", at=int(time()))
                room = Settings("Sala", (-10, 40, 10, 98), False, False, True, False)
                window.observe(old)
                window.save_settings(old.address, room)
                window.show_search()
                window.hear(new)
                window.empty.rows[new.address].replace_button.click()
                dlg = window.findChild(ReplacementDialog)
                dlg.previous.setCurrentIndex(dlg.previous.findData(old.address))
                dlg.since.setDateTime(QDateTime.fromSecsSinceEpoch(new.at))
                window.device_busy = False
                dlg.confirm.click()
                window.device_busy = True
                if (window.worker is not None or window.selected != new.address
                        or window.preferences[new.address] != room
                        or db.summary(new.address)[0] != 2 or old.address in window.tiles):
                    raise RuntimeError("Cambio di termometro non riuscito")
                evidence["replacement"] = True
                window.select(key)
                app.processEvents()
                if (
                    not window.selected
                    or not window.temperature.plot.data
                    or window.grab().isNull()
                ):
                    raise RuntimeError("Vista grafici non disponibile")
                evidence["gui"] = True
                from .branding import CONTACT, StudioDialog
                dialog = StudioDialog(window)
                if (dialog.art.logo.isNull() or dialog.email.text() != CONTACT
                        or VERSION not in window.studio.accessibleName()):
                    raise RuntimeError("Logo o contatti mancanti")
                dialog.close()
                evidence["studio"] = True
                dest = Path(temp) / "test.csv"
                db.export(window.selected, dest)
                if len(dest.read_text(encoding="utf-8-sig").splitlines()) < 2:
                    raise RuntimeError("CSV privo di letture")
                evidence["csv"] = True
            finally:
                window.close()
                app.processEvents()
        with closing(Archive(path)) as reopened:
            if not reopened.last or reopened.db.execute("PRAGMA integrity_check").fetchall() != [
                ("ok",)
            ]:
                raise RuntimeError("Verifica archivio non riuscita")
            evidence["sqlite"] = True
