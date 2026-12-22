"""Temi Qt per finestre, grafici, menu e campi modificabili."""

import re
from PySide6.QtCore import Qt
from PySide6.QtGui import QPalette, QColor
from PySide6.QtWidgets import QApplication
from .widgets import STYLE

COLORS = {
    "#14363B": "#E7F5F5",
    "#F2F6F5": "#101D22",
    "#FFFFFF": "#1A2C33",
    "white": "#1A2C33",
    "#D7E3E1": "#345058",
    "#BED1CF": "#526D73",
    "#006D62": "#9AF6E6",
    "#536D71": "#B4CCD0",
    "#AF4824": "#FFA581",
    "#116E95": "#74D0F9",
    "#9F371B": "#FFB299",
    "#EBF7F5": "#253F48",
    "#E8EFEE": "#1A2C33",
    "#637A7E": "#97AFB4",
    "#F8FFFD": "#243A42",
    "#E1F3EE": "#164541",
    "#007568": "#55CEB8",
    "#184954": "#90D5F2",
    "#DFEAE8": "#38545B",
}
# Le proprietà dei widget conservano il colore logico in entrambi i temi.
DARK = re.sub(r'(?<!")#[A-F0-9]{6}|\bwhite\b', lambda m: COLORS.get(m[0], m[0]), STYLE)
MODES = ("Automatico", "Chiaro", "Scuro")


def apply(mode):
    app = QApplication.instance()
    dark = mode == "Scuro" or (
        mode == "Automatico" and app.styleHints().colorScheme() == Qt.ColorScheme.Dark
    )
    if app.property("themeDark") is dark:
        return
    app.setProperty("themeDark", dark)
    palette = app.style().standardPalette()
    for role, base in (
        (QPalette.Base, "#FFFFFF"),
        (QPalette.Window, "#F2F6F5"),
        (QPalette.Button, "#FFFFFF"),
        (QPalette.WindowText, "#14363B"),
        (QPalette.Text, "#14363B"),
        (QPalette.ButtonText, "#14363B"),
        (QPalette.Highlight, "#006D62"),
        (QPalette.HighlightedText, "#FFFFFF"),
        (QPalette.PlaceholderText, "#536D71"),
    ):
        palette.setColor(role, QColor(COLORS[base] if dark else base))
    app.setPalette(palette)
    app.setStyleSheet(DARK if dark else STYLE)
    for window in app.topLevelWidgets():
        window.update()
