"""Contatti di Odd Studios e logo locale, disponibili anche senza rete."""

from pathlib import Path

from PySide6.QtCore import QRectF, Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import (QAbstractButton, QApplication, QDialog, QHBoxLayout,
                               QLabel, QPushButton, QSizePolicy, QVBoxLayout)

from .language import t
from .version import VERSION
from .widgets import label, MUTED, TEAL

LOGO = Path(__file__).with_name("assets") / "odd-studios.jpg"
CONTACT = "8odd.studios8@gmail.com"


def badge_icon():
    """Dettaglio circolare del marchio. Il dialogo mostra l'intero originale."""
    icon = QPixmap(108, 108)
    icon.fill(Qt.transparent)
    with QPainter(icon) as painter:
        painter.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        path = QPainterPath()
        path.addEllipse(QRectF(icon.rect()))
        painter.setClipPath(path)
        painter.drawPixmap(QRectF(icon.rect()), QPixmap(str(LOGO)), QRectF(165, 187, 575, 575))
    icon.setDevicePixelRatio(3)
    return icon


class StudioBadge(QPushButton):
    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName("studio")
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(266, 56)
        row = QHBoxLayout(self)
        row.setContentsMargins(11, 6, 14, 6)
        row.setSpacing(10)
        icon = QLabel()
        icon.setPixmap(badge_icon())
        row.addWidget(icon)
        row.addWidget(label("Odd Studios", 15, bold=True))
        row.addStretch()
        row.addWidget(label(f"v{VERSION}", 13, MUTED))
        row.addWidget(label("↗", 17, TEAL, True))
        for child in self.findChildren(QLabel):
            child.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.clicked.connect(self.open_contact)

    def localize(self):
        title = f"Odd Studios · {t('Contatti')} · Termometri BLE {VERSION}"
        self.setAccessibleName(title)
        self.setToolTip(title)

    def open_contact(self):
        show_contact(self.window())


def show_contact(parent):
    dialog = StudioDialog(parent)
    dialog.setAttribute(Qt.WA_DeleteOnClose)
    dialog.open()


class Artwork(QAbstractButton):
    def __init__(self):
        super().__init__()
        self.logo = QPixmap(str(LOGO))
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(160, 200)
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName("Odd Studios · " + t("Ingrandisci o riduci"))
        self.setToolTip(t("Ingrandisci o riduci"))
        self.clicked.connect(self.toggle_size)

    def toggle_size(self):
        dialog = self.window()
        if dialog.isMaximized():
            dialog.showNormal()
        else:
            dialog.showMaximized()

    def paintEvent(self, event):
        with QPainter(self) as painter:
            painter.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
            painter.setBrush(Qt.black)
            painter.setPen(Qt.NoPen)
            frame = QRectF(self.rect()).adjusted(1, 1, -1, -1)
            path = QPainterPath()
            path.addRoundedRect(frame, 12, 12)
            painter.fillPath(path, Qt.black)
            painter.setClipPath(path)
            rect = QRectF(self.logo.rect())
            rect.setSize(rect.size().scaled(frame.size(), Qt.KeepAspectRatio))
            rect.moveCenter(frame.center())
            painter.drawPixmap(rect, self.logo, QRectF(self.logo.rect()))
            if self.hasFocus():
                painter.setBrush(Qt.NoBrush)
                painter.setPen(self.palette().highlight().color())
                painter.drawPath(path)


class StudioDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle(f"Odd Studios · {t('Contatti')}")
        self.setWindowFlag(Qt.WindowMaximizeButtonHint)
        self.setSizeGripEnabled(True)
        box = QVBoxLayout(self)
        box.setContentsMargins(18, 16, 18, 20)
        box.setSpacing(12)
        top = QHBoxLayout()
        top.addWidget(label("Termometri BLE", 19, bold=True))
        top.addStretch()
        top.addWidget(label(f"v{VERSION}", 14, MUTED))
        box.addLayout(top)
        self.art = Artwork()
        box.addWidget(self.art, 1)
        self.email = QPushButton(CONTACT)
        self.email.setObjectName("studioMail")
        self.email.setCursor(Qt.PointingHandCursor)
        self.email.setAutoDefault(False)
        self.email.clicked.connect(self.write_email)
        box.addWidget(self.email)
        buttons = QHBoxLayout()
        self.copy = QPushButton(t("Copia indirizzo"))
        self.copy.clicked.connect(self.copy_email)
        buttons.addWidget(self.copy)
        buttons.addStretch()
        close = QPushButton(t("Chiudi"))
        close.clicked.connect(self.accept)
        buttons.addWidget(close)
        box.addLayout(buttons)
        height = min(680, parent.screen().availableGeometry().height() - 90)
        self.resize(396, height)

    def write_email(self):
        if not QDesktopServices.openUrl(QUrl("mailto:" + CONTACT)):
            self.copy_email()

    def copy_email(self):
        QApplication.clipboard().setText(CONTACT)
        self.copy.setText(t("Copiato"))
        QTimer.singleShot(1800, self, lambda: self.copy.setText(t("Copia indirizzo")))
