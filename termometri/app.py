"""Avvio desktop e proprietà delle risorse locali."""
import ctypes
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import sys

from PySide6.QtCore import QLockFile, QSettings, Qt, QRectF, QTimer
from PySide6.QtGui import QIcon, QPainter, QPen, QPixmap, QColor
from PySide6.QtWidgets import QApplication, QMessageBox

from .archive import Archive
from .backups import BackupWorker
from .widgets import STYLE
from .window import TITLE, Window


def app_icon():
    pix = QPixmap(128, 128)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#006D62"))
    p.drawRoundedRect(QRectF(3, 3, 122, 122), 30, 30)
    p.setBrush(QColor("white"))
    p.drawRoundedRect(QRectF(37, 18, 30, 75), 15, 15)
    p.drawEllipse(QRectF(27, 62, 50, 50))
    p.setBrush(QColor("#ED773F"))
    p.drawRoundedRect(QRectF(46, 41, 12, 49), 6, 6)
    p.drawEllipse(QRectF(36, 71, 32, 32))
    p.setPen(QPen(QColor("#FFFDF6"), 6, Qt.SolidLine, Qt.RoundCap))
    for i in range(3):
        p.drawLine(81, 31+i*15, 99-i%2*8, 31+i*15)
    p.end()
    return QIcon(pix)


def main():
    directory = Path(os.environ["LOCALAPPDATA"]) / TITLE
    directory.mkdir(exist_ok=True)
    logging.basicConfig(level=logging.WARNING, handlers=[
        RotatingFileHandler(directory / "app.log", maxBytes=500_000,
                            backupCount=2, encoding="utf-8")])
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("TermometriBLE.Desktop")
    app = QApplication(sys.argv)
    app.setApplicationName(TITLE)
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    app.setWindowIcon(app_icon())
    lock = QLockFile(str(directory / "finestra.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        user = ctypes.windll.user32
        user.FindWindowW.restype = ctypes.c_void_p
        handle = user.FindWindowW(None, TITLE)
        if handle:
            hwnd = ctypes.c_void_p(handle)
            if user.IsIconic(hwnd):
                user.ShowWindow(hwnd, 9)
            user.SetForegroundWindow(hwnd)
        else:
            QMessageBox.information(None, TITLE, "Verifica se l’app è già in avvio.")
        return 0
    try:
        db = Archive(directory / "storico.sqlite3")
        try:
            settings = QSettings(str(directory / "preferenze.ini"), QSettings.IniFormat)
            window = Window(db, settings)
            from .update_ui import attach
            attach(window)
            window.show()
            with BackupWorker(db.path) as copies:
                timer = QTimer(window)
                def check_backup():
                    if window.closing or window.batch is not None:
                        return
                    future = copies.schedule()
                    if future is not None:
                        future.add_done_callback(window.backup_done.emit)
                    timer.setInterval(3600_000)
                timer.timeout.connect(check_backup)
                timer.start(5000)
                return app.exec()
        finally:
            db.close()
    except Exception:
        logging.exception("Avvio fallito")
        QMessageBox.critical(None, TITLE, f"Avvio non riuscito. Consulta {directory / 'app.log'}")
        return 1
    finally:
        lock.unlock()
