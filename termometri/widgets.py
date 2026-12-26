from PySide6.QtCore import QEvent, Qt, Signal,QRectF
from PySide6.QtGui import QColor,QPainter,QPen
from PySide6.QtWidgets import QApplication,QWidget
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QSizePolicy, QStackedWidget, QVBoxLayout)
from .charts import Plot
from .protocol import number
from .language import t

INK = "#14363B"
TEAL = "#006D62"
MUTED = "#536D71"
TEMP = "#AF4824"
HUMIDITY = "#116E95"

STYLE = """
QWidget { font-family: 'Segoe UI'; font-size: 14px; color: #14363B; }
QWidget#base, QDialog { background: #F2F6F5; }
QFrame#card, QFrame#empty {
    background: white; border: 1px solid #D7E3E1; border-radius: 15px;
}
QLabel { background: transparent; border: none; }
QLabel#heading { font-size: 22px; font-weight: 650; }
QLabel#warning { color: #9F371B; font-weight: 600; }
QPushButton, QComboBox, QLineEdit, QDateTimeEdit, QSpinBox, QDoubleSpinBox {
    background: #FFFFFF; border: 1px solid #BED1CF; border-radius: 8px; padding: 7px 12px;
}
QPushButton:hover, QComboBox:hover { background: #EBF7F5; border-color: #409B8F; }
QPushButton:focus, QComboBox:focus, QLineEdit:focus { border: 2px solid #00877B; }
QPushButton:disabled {color: #637A7E; background: #E8EFEE;}
QPushButton#confirmSensors:enabled { background: #006D62; color: #FFFFFF; font-weight: 600; }
QPushButton#confirmSensors:enabled:hover { border: 2px solid #007568; }
QPushButton#studio { border-radius: 12px; padding: 0; }
QPushButton#studioMail { color: #006D62; font-size: 16px; font-weight: 600; }
QPushButton#sensor {background: white; border: 1px solid #D7E3E1; border-radius: 12px;}
QPushButton#sensor:hover {border-color: #529D93; background: #F8FFFD;}
QPushButton#sensor:checked {background: #E1F3EE; border: 2px solid #007568;}
QPushButton#sensor:focus {border: 2px solid #184954;}
QPushButton#sensorTitle {
    font-size: 21px; font-weight: 600; text-align: left;
    background: transparent; padding: 2px 0; border: 0;
}
QPushButton#sensorTitle:hover, QPushButton#sensorTitle:focus {
    color: #006D62; text-decoration: underline;
}
QLineEdit#rename {font-size: 17px; padding: 4px 8px; color: #14363B;}
QComboBox { min-width: 120px; }
QComboBox QAbstractItemView, QMenu, QCalendarWidget QAbstractItemView {
    background-color: #FFFFFF; alternate-background-color: #F2F6F5;
    color: #14363B; selection-background-color: #006D62; selection-color: #FFFFFF;
    border: 1px solid #BED1CF; outline: 0;
}
QComboBox QAbstractItemView::item, QMenu::item { padding: 6px 12px; }
QComboBox QAbstractItemView::item:hover, QMenu::item:hover {
    background: #E1F3EE; color: #14363B;
}
QComboBox QAbstractItemView::item:selected, QMenu::item:selected {
    background: #006D62; color: #FFFFFF;
}
QCalendarWidget QWidget#qt_calendar_navigationbar { background: #E1F3EE; }
QCalendarWidget QToolButton, QCalendarWidget QSpinBox {
    background: #FFFFFF; color: #14363B; padding: 4px; border-radius: 4px;
}
QLineEdit, QDateTimeEdit { color: #14363B; selection-background-color: #006D62; selection-color: #FFFFFF; }
QScrollArea, QWidget#list {border: none; background: transparent;}
QToolTip {color: #14363B; background: #FFFFFF; padding: 4px;}
QTableWidget, QListWidget { color:#14363B; background:#FFFFFF; gridline-color:#DFEAE8;
    border:1px solid #BED1CF; selection-background-color:#006D62; selection-color:#FFFFFF; }
QHeaderView::section {background:#E1F3EE; color:#14363B; padding:6px; border:none; font-weight:600;}
QMenu::item { padding: 7px 26px; }
QMenu::item:disabled {color: #637A7E;}
QCheckBox:disabled {color: #637A7E;}
QCheckBox::indicator:unchecked {width:13px;height:13px;border:1px solid #637A7E;border-radius:3px;background:#FFFFFF;}
QCheckBox::indicator:unchecked:disabled {background:#E8EFEE;border-color:#BED1CF;}
QListWidget::item {padding: 4px;}
QMenu::separator { height:1px; background:#BED1CF; margin:4px 8px; }
QPushButton::menu-indicator {subcontrol-position: center right; right: 3px;}
"""
STYLE += "".join('QLabel[tone="'+color+'"] {color:'+color+';}\n'
                 for color in (INK,MUTED,TEAL,TEMP,HUMIDITY))


def tone(item, color):
    if item.property("tone") != color:
        item.setProperty("tone",color)
        item.style().unpolish(item)
        item.style().polish(item)
        item.update()


def label(text="", size=14, color=INK, bold=False):
    item = QLabel(text)
    item.setTextFormat(Qt.PlainText)
    item.setProperty("tone",color)
    item.setStyleSheet(f"font-size: {size}px; font-weight: {600 if bold else 400};")
    return item


def set_short(widget, text, pixels):
    widget.setText(widget.fontMetrics().elidedText(text, Qt.ElideRight, max(40, pixels)))
    widget.setToolTip(text)


class SensorTitle(QStackedWidget):
    """Titolo modificabile. L'editor mantiene l'identità di inizio modifica."""
    renamed = Signal(str, str)

    def __init__(self):
        super().__init__()
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.button = QPushButton()
        self.button.setObjectName("sensorTitle")
        self.button.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.button.setCursor(Qt.PointingHandCursor)
        self.button.clicked.connect(self.begin)
        self.addWidget(self.button)
        self.field = QLineEdit()
        self.field.setObjectName("rename")
        self.field.setMaxLength(30)
        self.field.setAccessibleName("Nome del sensore")
        self.field.setToolTip("Invio per salvare, Esc per annullare")
        self.field.installEventFilter(self)
        self.field.editingFinished.connect(self.finish)
        self.addWidget(self.field)
        self.key = self.editing = None
        self.alias = self.identity = ""

    def display(self, sample, alias):
        if self.editing and self.editing != sample.address:
            self.finish()
        self.key = sample.address
        self.alias = alias
        self.identity = f"{sample.model}  ·  {sample.code}"
        self.render_title()

    def render_title(self):
        title = f"{self.alias}   ·   {self.identity}" if self.alias else self.identity
        metrics = self.button.fontMetrics()
        width = max(40, self.width()-5)
        caption = self.alias if self.alias and metrics.horizontalAdvance(title) > width else title
        visible = metrics.elidedText(caption, Qt.ElideRight, width)
        self.button.setText(visible.replace("&", "&&"))
        self.button.setToolTip(f"{title} — Clic per rinominare")
        self.button.setAccessibleName(f"Rinomina {title}")

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.render_title()

    def begin(self):
        if self.editing or not self.key:
            return
        self.editing = self.key
        self.field.setText(self.alias)
        self.field.setPlaceholderText(self.identity)
        self.setCurrentWidget(self.field)
        self.field.setFocus()
        self.field.selectAll()

    def finish(self, save=True):
        if not self.editing:
            return
        key, self.editing = self.editing, None
        alias = self.field.text().strip()
        self.setCurrentWidget(self.button)
        if save and alias != self.alias:
            self.renamed.emit(key, alias)

    def eventFilter(self, obj, event):
        if obj is self.field and event.type() == QEvent.KeyPress:
            if event.key() in (Qt.Key_Escape, Qt.Key_Enter, Qt.Key_Return):
                self.finish(save=event.key() != Qt.Key_Escape)
                self.button.setFocus()
                return True
        return super().eventFilter(obj, event)


class Battery(QWidget):
    def __init__(self):
        super().__init__()
        self.level=None
        self.setFixedSize(31,20)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)

    def set_level(self,level):
        if self.level!=level:
            self.level=level
            self.update()

    def paintEvent(self,event):
        dark=QApplication.instance().property("themeDark")
        ink=QColor(("#B4CCD0" if dark else MUTED) if self.level is None else
                   ("#FFA581" if dark else TEMP) if self.level==0 else
                   ("#9AF6E6" if dark else TEAL))
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(ink,1.6))
        p.drawRoundedRect(QRectF(1,3,24,14),3,3)
        p.fillRect(27,7,2,6,ink)
        if self.level is None:
            p.drawLine(9,10,17,10)
        else:
            for i in range(self.level+1):p.fillRect(4+i*6,6,5,8,ink)
        p.end()


class Tile(QPushButton):
    rename_requested = Signal()

    def __init__(self):
        super().__init__()
        self.setCheckable(True)
        self.setObjectName("sensor")
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(122)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(17, 12, 17, 12)
        layout.setSpacing(3)
        self.name = label("", 16, INK, True)
        self.values = label("", 22, INK, True)
        self.details = label("", 13, MUTED)
        self.battery=Battery()
        header=QHBoxLayout()
        header.addWidget(self.name,1)
        header.addWidget(self.battery)
        layout.addLayout(header)
        for w in [self.name,self.values,self.details]:w.setAttribute(Qt.WA_TransparentForMouseEvents)
        layout.addWidget(self.values)
        layout.addWidget(self.details)

    def mouseReleaseEvent(self, event):
        rename = (event.button() == Qt.LeftButton and self.isDown() and self.isChecked()
                  and self.name.geometry().contains(event.position().toPoint()))
        super().mouseReleaseEvent(event)
        if rename:
            self.rename_requested.emit()

    def update_value(self, sample, alias, state, fahrenheit, alert):
        name = f"{alias or sample.model}  ·  {sample.code}"
        set_short(self.name,name,174)
        self.battery.set_level(sample.battery)
        level=t("Batteria")+" "+t({0:"bassa",1:"media",2:"alta"}.get(sample.battery,"n.d."))
        self.setToolTip(f"{name} · {level}")
        unit = "°F" if fahrenheit else "°C"
        self.values.setText(f"{number(sample.celsius, fahrenheit)} {unit}     {sample.humidity} %")
        local=t(state)
        if state.startswith("Ricevuto "):local=t("Ricevuto {} s fa").format(state.split()[1])
        if " · " in state:local=" · ".join(t(s) for s in state.split(" · "))
        self.details.setText((t("Avviso")+"   ·   " if alert else "") + local)
        color = TEMP if alert or state.startswith("Batteria scarica") else (TEAL if state.startswith(("Ricevuto", "Appena")) else MUTED)
        tone(self.details,color)
        self.setAccessibleName(f"{name}, {self.values.text()}, {level}, {self.details.text()}")


class Metric(QFrame):
    def __init__(self, temperature):
        super().__init__()
        self.setObjectName("card")
        self.temperature = temperature
        color = TEMP if temperature else HUMIDITY
        title = "Temperatura · ultima lettura" if temperature else "Umidità · ultima lettura"
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 12, 20, 10)
        layout.setSpacing(0)
        head = QHBoxLayout()
        group = QVBoxLayout()
        group.setSpacing(0)
        group.addWidget(label(title, 14, color, True))
        self.current = label("", 34, INK, True)
        group.addWidget(self.current)
        head.addLayout(group)
        head.addStretch()
        self.stats = label("", 14, MUTED)
        head.addWidget(self.stats)
        layout.addLayout(head)
        self.plot = Plot(temperature)
        self.plot.setAccessibleName(title)
        layout.addWidget(self.plot, 1)

    def refresh(self, sample, rows, start, end, fahrenheit):
        self.plot.display(rows, start, end, fahrenheit)
        v = number(sample.celsius, fahrenheit) if self.temperature else str(sample.humidity)
        suffix = self.plot.unit
        self.current.setText(f"{v} {suffix}")
        if self.plot.data:
            low, high = map(self.plot.value, (self.plot.minimum, self.plot.maximum))
            self.stats.setText(f"Min  {low} {suffix}     Max  {high} {suffix}")
        else:
            self.stats.clear()
