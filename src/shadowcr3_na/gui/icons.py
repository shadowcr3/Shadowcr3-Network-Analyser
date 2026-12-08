"""Vector icons drawn in code, so the brand needs no image files and stays crisp at any DPI."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap

from shadowcr3_na import branding as brand


def _canvas(size: int, scale: int = 3) -> tuple[QPixmap, QPainter]:
    pm = QPixmap(size * scale, size * scale)
    pm.fill(Qt.GlobalColor.transparent)
    pm.setDevicePixelRatio(scale)
    p = QPainter(pm)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
    return pm, p


def draw_icon(kind: str, color: str | QColor, size: int = 22) -> QIcon:
    pm, p = _canvas(size)
    s = float(size)
    pen = QPen(QColor(color), s * 0.085)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    c = s / 2
    if kind == "map":  # a small web: hub with three spokes
        hub, nodes = QPointF(c, c), [QPointF(s * .2, s * .24), QPointF(s * .82, s * .3),
                                      QPointF(s * .5, s * .86)]
        for n in nodes:
            p.drawLine(hub, n)
            p.drawEllipse(n, s * .09, s * .09)
        p.setBrush(QColor(color))
        p.drawEllipse(hub, s * .13, s * .13)
    elif kind == "assets":  # monitor
        p.drawRoundedRect(QRectF(s * .14, s * .18, s * .72, s * .5), s * .08, s * .08)
        p.drawLine(QPointF(c, s * .68), QPointF(c, s * .82))
        p.drawLine(QPointF(s * .3, s * .84), QPointF(s * .7, s * .84))
    elif kind == "packets":  # a packet: box with a header and payload lines
        p.drawRoundedRect(QRectF(s * .14, s * .22, s * .72, s * .56), s * .08, s * .08)
        p.drawLine(QPointF(s * .14, s * .4), QPointF(s * .86, s * .4))
        p.drawLine(QPointF(s * .28, s * .56), QPointF(s * .7, s * .56))
        p.drawLine(QPointF(s * .28, s * .68), QPointF(s * .55, s * .68))
    elif kind == "alerts":  # warning triangle
        path = QPainterPath()
        path.moveTo(c, s * .14)
        path.lineTo(s * .88, s * .8)
        path.lineTo(s * .12, s * .8)
        path.closeSubpath()
        p.drawPath(path)
        p.drawLine(QPointF(c, s * .4), QPointF(c, s * .6))
        p.drawPoint(QPointF(c, s * .7))
    elif kind == "recon":  # radar
        p.drawEllipse(QPointF(c, c), s * .38, s * .38)
        p.drawEllipse(QPointF(c, c), s * .18, s * .18)
        p.drawLine(QPointF(c, c), QPointF(s * .74, s * .26))
    elif kind == "investigations":  # magnifier
        p.drawEllipse(QPointF(s * .44, s * .44), s * .26, s * .26)
        p.drawLine(QPointF(s * .63, s * .63), QPointF(s * .84, s * .84))
    elif kind == "integrations":  # plug
        p.drawRoundedRect(QRectF(s * .26, s * .36, s * .48, s * .3), s * .08, s * .08)
        p.drawLine(QPointF(s * .38, s * .36), QPointF(s * .38, s * .16))
        p.drawLine(QPointF(s * .62, s * .36), QPointF(s * .62, s * .16))
        p.drawLine(QPointF(c, s * .66), QPointF(c, s * .86))
    p.end()
    return QIcon(pm)


def brand_icon(size: int = 64) -> QIcon:
    """The CR3 mark: a teal rounded square with the letters in navy."""
    pm, p = _canvas(size)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(brand.ACCENT))
    p.drawRoundedRect(QRectF(0, 0, size, size), size * .22, size * .22)
    font = QFont("Arial")
    font.setBold(True)
    font.setPixelSize(max(int(size * .36), 6))
    p.setFont(font)
    p.setPen(QColor(brand.NAVY))
    p.drawText(QRectF(0, 0, size, size), int(Qt.AlignmentFlag.AlignCenter), "CR3")
    p.end()
    return QIcon(pm)
