"""Grafico temporale con estremi reali, interruzioni e lettura al puntatore."""
from bisect import bisect_left
from datetime import datetime
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget, QToolTip, QApplication

from .protocol import number
from .language import t
from .daily import Day, LONG_VIEW

GAP = 180


def interpolate(left,right,at,limit=3600):
    """Solo visualizzazione. Mai oltre i due estremi o nelle lacune lunghe."""
    t0,x0=left
    t1,x1=right
    if not t0<at<t1 or t1-t0>limit or t1//60-t0//60<2:
        return None
    return x0+(x1-x0)*(at-t0)/(t1-t0)


def fmt_time(at, span):
    fmt = "%H:%M" if span <= 90000 else ("%m/%Y" if span > LONG_VIEW else "%d/%m")
    return datetime.fromtimestamp(at).strftime(fmt)


def compact(rows, start, span, pixels):
    """Mantiene in ordine primo, ultimo, minimo e massimo per pixel e le lacune."""
    if len(rows) <= pixels * 4:
        return rows
    result, group = [], []
    bucket = None
    for row in rows:
        key = (row[0] - start) * pixels // span
        if group and (bucket != key or row[0] - group[-1][0] > GAP):
            result.extend(extremes(group))
            group = []
        group.append(row)
        bucket = key
    return result + extremes(group)


def extremes(group):
    return sorted({group[0], group[-1], min(group, key=lambda p:p[1]),
                   max(group, key=lambda p:p[1])})


def segments(rows, start, span, pixels, show_gaps=False):
    """Separa le lacune sui dati originali prima di ridurre i punti per pixel."""
    first = 0
    for i in range(1, len(rows)):
        if (rows[i][0] - rows[i-1][0] > GAP or
              (show_gaps and rows[i][0]//60-rows[i-1][0]//60>1)):
            yield compact(rows[first:i], start, span, pixels)
            first = i
    if rows:
        yield compact(rows[first:], start, span, pixels)


class Plot(QWidget):
    def __init__(self, temperature):
        super().__init__()
        self.temperature = temperature
        self.interpolate_gaps=False
        self.color = QColor("#B14B27" if temperature else "#116E95")
        self.setMinimumHeight(96)
        self.setMouseTracking(True)
        self.data = []
        self.bands = []
        self.daily = False
        self.estimated = set()
        self.minute_only = set()
        self.verified = set()
        self.start, self.end = 0, 1
        self.unit = ""

    def display(self, rows, start, end, fahrenheit):
        self.start, self.end = start, end
        self.unit = ("°F" if fahrenheit else "°C") if self.temperature else "%"
        self.daily = bool(rows and isinstance(rows[0], Day))
        self.estimated = set() if self.daily else {i for i,r in enumerate(rows) if r[7]}
        self.minute_only = set() if self.daily else {i for i,r in enumerate(rows) if r[8]}
        self.verified = set() if self.daily else {i for i,r in enumerate(rows) if r[9]}
        def display_value(value):
            return value*1.8+32 if self.temperature and fahrenheit else value
        if self.daily:
            self.bands = [(r.at,display_value(r.t_min),display_value(r.t_max)) if self.temperature
                          else (r.at,r.h_min,r.h_max) for r in rows]
            self.data = [(t,lo) for t,lo,_ in self.bands]
        else:
            self.data = [(r[0],display_value(r[1] if self.temperature else r[2])) for r in rows]
            i = 3 if self.temperature else 5
            self.bands = [(r[0],display_value(r[i]),display_value(r[i+1])) for r in rows]
        if self.data:
            self.minimum = min(lo for _,lo,_ in self.bands)
            self.maximum = max(hi for _,_,hi in self.bands)
        self.update()

    def value(self, v):
        return number(v) if self.temperature else str(int(v))

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        span = self.end - self.start
        x0, width = 46, max(1,self.width() - 81)
        y0, height = 13, self.height() - 42
        p.setFont(QFont("Segoe UI", 9))
        dark = QApplication.instance().property("themeDark")
        axes = QColor("#B1CACD" if dark else "#556C71")
        grid = QColor("#38545B" if dark else "#DFEAE8")
        self.color = QColor(("#FFA581" if self.temperature else "#74D0F9") if dark else
                            ("#B14B27" if self.temperature else "#116E95"))
        p.setPen(axes)
        if not self.data:
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, t("Nessuna misura nel periodo"))
            p.end()
            return
        lo, hi = self.minimum, self.maximum
        factor = 10 if self.temperature else 1
        step = max(5 if self.temperature else 1, math.ceil((hi - lo) * factor / 2))
        middle = round((hi + lo) * factor / 2)
        top, bottom = (middle + step) / factor, (middle - step) / factor
        for i, v in enumerate([top, middle / factor, bottom]):
            y = y0 + height * i / 2
            p.setPen(axes)
            p.drawText(QRectF(0, y-11, 39, 22), Qt.AlignRight | Qt.AlignVCenter, self.value(v))
            p.setPen(QPen(grid, 1, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(x0, y), QPointF(x0+width, y))
        p.setPen(axes)
        for i in range(5):
            x = x0 + i * width / 4
            label = fmt_time(self.start + span * i / 4, span)
            p.drawText(QRectF(x-34, y0+height+6, 68, 20), Qt.AlignCenter, label)
        band = QColor(self.color)
        band.setAlpha(190 if self.daily else 105)
        weight = max(1.0,min(6,width*86400/span*.8)) if self.daily else 1.2
        p.setPen(QPen(band,weight,Qt.SolidLine,Qt.RoundCap))
        for at,lower,upper in self.bands:
            if not self.daily and lower == upper:
                continue
            x = x0 + (at-self.start)*width/span
            y = y0 + (top-upper)*height/(top-bottom)
            y2 = y0 + (top-lower)*height/(top-bottom)
            p.drawLine(QPointF(x,y),QPointF(x,max(y+1,y2)))
        if self.daily:
            p.end()
            return
        path = QPainterPath()
        dots = []
        if self.interpolate_gaps:
            p.setPen(QPen(self.color,1.8,Qt.DashLine))
            for left,right in zip(self.data,self.data[1:]):
                if interpolate(left,right,(left[0]+right[0])/2) is not None:
                    def pos(point):
                        return QPointF(x0+(point[0]-self.start)*width/span,y0+(top-point[1])*height/(top-bottom))
                    p.drawLine(pos(left),pos(right))
        for series in segments(self.data, self.start, span, width,self.interpolate_gaps):
            for i, (at, val) in enumerate(series):
                point = QPointF(x0 + (at-self.start)*width/span,
                                y0 + (top-val)*height/(top-bottom))
                if i == 0:
                    path.moveTo(point)
                else:
                    path.lineTo(point)
            if len(series) == 1:
                dots.append(point)
        p.setPen(QPen(self.color, 2.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPath(path)
        p.setPen(Qt.NoPen)
        p.setBrush(self.color)
        for pos in dots:
            p.drawEllipse(pos, 2.5, 2.5)
        p.drawEllipse(point, 4, 4)
        p.end()

    def mouseMoveEvent(self, event):
        if not self.data:
            return
        scale = (self.end-self.start) / max(self.width()-81, 1)
        at = self.start + (event.position().x()-46)*scale
        idx = bisect_left(self.data, (at,))
        chosen = min(range(max(0,idx-1),min(idx+1,len(self.data))),key=lambda i:abs(self.data[i][0]-at))
        t, value = self.data[chosen]
        if self.daily:
            if abs(t-at)>max(45000,scale):
                QToolTip.hideText()
                return
            _,low,high = self.bands[chosen]
            stamp = datetime.fromtimestamp(t).strftime("%d/%m/%Y")
            text = f"{stamp}    {self.value(low)} – {self.value(high)} {self.unit}"
            QToolTip.showText(event.globalPosition().toPoint(),text,self)
            return
        if self.interpolate_gaps and 0<idx<len(self.data) and abs(t-at)>max(1,scale):
            estimate=interpolate(self.data[idx-1],self.data[idx],at)
            if estimate is not None:
                stamp=datetime.fromtimestamp(at).strftime("%d/%m/%Y  %H:%M")
                value=f"{estimate:.1f}".replace(".",",")
                QToolTip.showText(event.globalPosition().toPoint(),f"{stamp} · Interpolato  {value} {self.unit}",self)
                return
        gap = 0 < idx < len(self.data) and self.data[idx][0] - self.data[idx-1][0] > GAP
        if abs(t-at) > (90 if gap else max(90, 8*scale)):
            QToolTip.hideText()
            return
        fmt = "%d/%m/%Y  %H:%M" if chosen in self.minute_only else "%d/%m/%Y  %H:%M:%S"
        stamp = datetime.fromtimestamp(t).strftime(fmt)
        approx = " (ora stimata)" if chosen in self.estimated else ""
        if chosen in self.verified:
            approx = " (secondo verificato)"
        text = f"{stamp}{approx}    {self.value(value)} {self.unit}"
        QToolTip.showText(event.globalPosition().toPoint(), text, self)
