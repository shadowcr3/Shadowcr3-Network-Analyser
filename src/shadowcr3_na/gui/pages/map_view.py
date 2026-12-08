"""The connection web: a radar-style canvas with the router at the centre.

Painting is custom (glowing orbs, evidence-styled links, ripples and a sweep) and the
animation only runs while the view is visible. The scene is rebuilt only when the map's
signature changes, so a steady network never flickers.
"""
from __future__ import annotations

import html
import math
import random
import time

from PySide6.QtCore import QPointF, QRect, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QConicalGradient,
    QFont,
    QFontMetricsF,
    QHideEvent,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPainterPathStroker,
    QPen,
    QRadialGradient,
    QResizeEvent,
    QShowEvent,
    QWheelEvent,
)
from PySide6.QtWidgets import (
    QGraphicsItem,
    QGraphicsScene,
    QGraphicsView,
    QStyleOptionGraphicsItem,
    QWidget,
)

from shadowcr3_na import branding as brand
from shadowcr3_na.core.wifimap import MapEdge, MapNode, WifiMap, web_layout, web_rings

W, H = 1000.0, 700.0
CENTER = QPointF(W / 2, H / 2)
COLORS = {"gateway": brand.ROUTER, "self": brand.SELF, "device": brand.DEVICE,
          "external": brand.EXTERNAL}
RADIUS = {"gateway": 30.0, "self": 22.0, "device": 17.0, "external": 12.0}


class NodeItem(QGraphicsItem):
    def __init__(self, node: MapNode, view: MapView) -> None:
        super().__init__()
        self.node = node
        self._view = view
        self.r = RADIUS[node.role]
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setAcceptHoverEvents(True)
        self.setZValue(4 if node.role == "gateway" else 3)
        self.setOpacity(1.0 if node.present else 0.42)
        lines = [f"{node.label}", f"IP: {node.ip or 'unknown'}", f"MAC: {node.mac or 'unknown'}",
                 "online now" if node.present else "not seen recently"]
        self.setToolTip("<pre>" + html.escape("\n".join(lines)) + "</pre>")

    def boundingRect(self) -> QRectF:
        glow = self.r * 2.4
        return QRectF(-max(glow, 80), -glow, 2 * max(glow, 80), glow + max(glow, self.r + 46))

    def shape(self) -> QPainterPath:
        path = QPainterPath()
        path.addEllipse(QPointF(0, 0), self.r + 6, self.r + 6)
        return path

    def paint(self, p: QPainter, _option: QStyleOptionGraphicsItem,
              _widget: QWidget | None = None) -> None:
        n, r = self.node, self.r
        color = QColor(COLORS[n.role])
        glow = QRadialGradient(0, 0, r * 2.4)
        rgb = (color.red(), color.green(), color.blue())
        glow.setColorAt(0, QColor(*rgb, 120 if n.role == "gateway" else 78))
        glow.setColorAt(1, QColor(*rgb, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(glow))
        p.drawEllipse(QPointF(0, 0), r * 2.4, r * 2.4)
        orb = QRadialGradient(-r * 0.3, -r * 0.35, r * 1.4)
        orb.setColorAt(0, color.lighter(160))
        orb.setColorAt(1, color.darker(135))
        p.setBrush(QBrush(orb))
        p.setPen(QPen(color.lighter(125), 1.4))
        p.drawEllipse(QPointF(0, 0), r, r)
        self._glyph(p, r)
        p.setBrush(Qt.BrushStyle.NoBrush)
        if n.is_new:
            p.setPen(QPen(QColor(brand.NEW), 2.4, Qt.PenStyle.DashLine))
            p.drawEllipse(QPointF(0, 0), r + 6, r + 6)
        if n.uncertain:
            p.setPen(QPen(QColor(brand.UNCERTAIN), 2, Qt.PenStyle.DotLine))
            p.drawEllipse(QPointF(0, 0), r + 10, r + 10)
        if self.isSelected() or self._view.hovered == n.id:
            p.setPen(QPen(QColor("#FFFFFF"), 2.2))
            p.drawEllipse(QPointF(0, 0), r + 4, r + 4)
        self._label(p, r)

    def _glyph(self, p: QPainter, r: float) -> None:
        white = QColor(255, 255, 255, 235)
        role = self.node.role
        if role == "gateway":  # Wi-Fi arcs
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(white, 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            for k in (0.28, 0.52, 0.76):
                rad = r * k
                p.drawArc(QRectF(-rad, r * 0.28 - rad, 2 * rad, 2 * rad), 45 * 16, 90 * 16)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(white)
            p.drawEllipse(QPointF(0, r * 0.32), 2.2, 2.2)
        elif role == "self":  # laptop
            p.setPen(QPen(white, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(QRectF(-r * 0.42, -r * 0.4, r * 0.84, r * 0.58), 2, 2)
            p.drawLine(QPointF(-r * 0.55, r * 0.34), QPointF(r * 0.55, r * 0.34))
        elif role == "external":  # globe
            p.setPen(QPen(white, 1.4))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QPointF(0, 0), r * 0.5, r * 0.5)
            p.drawEllipse(QPointF(0, 0), r * 0.2, r * 0.5)
            p.drawLine(QPointF(-r * 0.5, 0), QPointF(r * 0.5, 0))
        else:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(white)
            p.drawEllipse(QPointF(0, 0), r * 0.26, r * 0.26)

    def _label(self, p: QPainter, r: float) -> None:
        n = self.node
        font = QFont()
        font.setPointSizeF(9.0)
        font.setBold(n.role in ("gateway", "self"))
        p.setFont(font)
        title = n.label if len(n.label) <= 22 else n.label[:21] + "..."
        box = QRectF(-90, r + 5, 180, 16)
        p.setPen(QColor(0, 0, 0, 150))
        p.drawText(box.translated(0.8, 0.8), int(Qt.AlignmentFlag.AlignHCenter), title)
        p.setPen(QColor("#EAF2FF"))
        p.drawText(box, int(Qt.AlignmentFlag.AlignHCenter), title)
        if n.ip and n.label != n.ip and n.role != "external":
            small = QFont()
            small.setPointSizeF(7.5)
            p.setFont(small)
            p.setPen(QColor(brand.BAND_TEXT))
            p.drawText(QRectF(-90, r + 20, 180, 14), int(Qt.AlignmentFlag.AlignHCenter), n.ip)

    def hoverEnterEvent(self, event: object) -> None:  # noqa: N802
        self._view.set_hover(self.node.id)

    def hoverLeaveEvent(self, event: object) -> None:  # noqa: N802
        self._view.set_hover(None)


class EdgeItem(QGraphicsItem):
    def __init__(self, edge: MapEdge, a: QPointF, b: QPointF, view: MapView) -> None:
        super().__init__()
        self.edge = edge
        self._view = view
        self._path = QPainterPath(a)
        if edge.kind == "observed":
            mid = (a + b) / 2
            self._path.quadTo(mid + (CENTER - mid) * 0.35, b)
        else:
            self._path.lineTo(b)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setZValue(1)
        self.setToolTip("<pre>" + html.escape(
            f"{edge.kind} link\n{', '.join(edge.protocols) or 'same network segment (inferred)'}") + "</pre>")

    def boundingRect(self) -> QRectF:
        return self._path.boundingRect().adjusted(-8, -8, 8, 8)

    def shape(self) -> QPainterPath:
        stroker = QPainterPathStroker()
        stroker.setWidth(12)
        return stroker.createStroke(self._path)

    def paint(self, p: QPainter, _option: QStyleOptionGraphicsItem,
              _widget: QWidget | None = None) -> None:
        e = self.edge
        hot = self.isSelected() or self._view.hovered in (e.a, e.b)
        if e.kind == "observed":
            width = 2.0 if e.bytes is None else 1.6 + min(math.log10(e.bytes + 1), 4) * 0.6
            pen = QPen(QColor(127, 178, 255, 255 if hot else 175), width)
        else:
            pen = QPen(QColor(25, 195, 177, 190 if hot else 92), 1.4 if not hot else 2.2,
                       Qt.PenStyle.CustomDashLine)
            pen.setDashPattern([3.0, 5.0])
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(self._path)


class MapView(QGraphicsView):
    node_selected = Signal(str)
    edge_selected = Signal(str, str)
    selection_cleared = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._scene = QGraphicsScene(self)
        self._bounds = QRectF(0, 0, W, H)
        self._rings: list[tuple[float, float]] = [(200.0, 130.0), (350.0, 230.0)]
        self._scene.setSceneRect(QRectF(-600, -450, W + 1200, H + 900))
        self.setScene(self._scene)
        self.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing
                            | QPainter.RenderHint.SmoothPixmapTransform)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setFrameShape(QGraphicsView.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setCacheMode(QGraphicsView.CacheModeFlag.CacheBackground)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName("Network connection web")
        self.setMinimumSize(420, 320)
        self.hovered: str | None = None
        self._signature: int | None = None
        self._auto_fit = True
        self._animate = True
        rng = random.Random(7)
        self._stars = [(rng.uniform(-1400, 2400), rng.uniform(-1000, 1700), rng.uniform(0.6, 1.8))
                       for _ in range(420)]
        self._timer = QTimer(self)
        self._timer.setInterval(40)
        self._timer.timeout.connect(self.viewport().update)
        self._scene.selectionChanged.connect(self._on_selection)

    # ---- data ------------------------------------------------------------------------

    def show_map(self, wmap: WifiMap, signature: int, force: bool = False) -> bool:
        """Rebuild only when the map changed. Returns True if the scene was rebuilt."""
        if not force and signature == self._signature:
            return False
        selected = next((i.node.id for i in self._scene.selectedItems() if isinstance(i, NodeItem)), None)
        self._signature = signature
        self._scene.blockSignals(True)
        self._scene.clear()
        pos = {k: QPointF(*v) for k, v in web_layout(wmap, W, H).items()}
        self._rings = web_rings(wmap) or [(200.0, 130.0)]
        xs = [p.x() for p in pos.values()] or [0.0]
        ys = [p.y() for p in pos.values()] or [0.0]
        self._bounds = QRectF(min(xs) - 90, min(ys) - 80, max(xs) - min(xs) + 180, max(ys) - min(ys) + 190)
        self._scene.setSceneRect(self._bounds.adjusted(-700, -500, 700, 500))
        for e in wmap.edges:
            if e.a in pos and e.b in pos:
                self._scene.addItem(EdgeItem(e, pos[e.a], pos[e.b], self))
        for n in wmap.nodes:
            item = NodeItem(n, self)
            item.setPos(pos[n.id])
            self._scene.addItem(item)
            if n.id == selected:
                item.setSelected(True)
        self._scene.blockSignals(False)
        if self._auto_fit:
            self.fit()
        self.viewport().update()
        return True

    def node_count(self) -> int:
        return sum(isinstance(i, NodeItem) for i in self._scene.items())

    def edge_count(self) -> int:
        return sum(isinstance(i, EdgeItem) for i in self._scene.items())

    def select_node(self, node_id: str) -> bool:
        for item in self._scene.items():
            if isinstance(item, NodeItem) and item.node.id == node_id:
                self._scene.clearSelection()
                item.setSelected(True)
                return True
        return False

    def set_hover(self, node_id: str | None) -> None:
        self.hovered = node_id
        self._scene.update()

    def set_animated(self, on: bool) -> None:
        self._animate = on
        self.viewport().update()

    # ---- view -------------------------------------------------------------------------------

    def fit(self) -> None:
        self._auto_fit = True
        self.fitInView(self._bounds, Qt.AspectRatioMode.KeepAspectRatio)

    def _zoom(self, factor: float) -> None:
        scale = self.transform().m11() * factor
        if 0.25 <= scale <= 5:
            self._auto_fit = False
            self.scale(factor, factor)

    def wheelEvent(self, event: QWheelEvent) -> None:  # noqa: N802
        self._zoom(1.15 ** (event.angleDelta().y() / 120))

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        key = event.key()
        if key in (Qt.Key.Key_Plus, Qt.Key.Key_Equal):
            self._zoom(1.2)
        elif key == Qt.Key.Key_Minus:
            self._zoom(1 / 1.2)
        elif key == Qt.Key.Key_0:
            self.fit()
        else:
            super().keyPressEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        self.fit()

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802
        super().resizeEvent(event)
        if self._auto_fit:
            self.fit()

    def showEvent(self, event: QShowEvent) -> None:  # noqa: N802
        super().showEvent(event)
        if self._animate:
            self._timer.start()

    def hideEvent(self, event: QHideEvent) -> None:  # noqa: N802
        self._timer.stop()
        super().hideEvent(event)

    def _on_selection(self) -> None:
        for item in self._scene.selectedItems():
            if isinstance(item, NodeItem):
                self.node_selected.emit(item.node.id)
                return
            if isinstance(item, EdgeItem):
                self.edge_selected.emit(item.edge.a, item.edge.b)
                return
        self.selection_cleared.emit()

    # ---- painting ----------------------------------------------------------------------------

    def drawBackground(self, painter: QPainter, rect: QRectF | QRect) -> None:  # noqa: N802
        rx_max = max(r[0] for r in self._rings)
        bg = QRadialGradient(CENTER, rx_max * 2.2)
        bg.setColorAt(0.0, QColor("#1A2A4A"))
        bg.setColorAt(0.5, QColor("#0F1830"))
        bg.setColorAt(1.0, QColor("#090E1C"))
        painter.fillRect(rect, QBrush(bg))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for k, (rx, ry) in enumerate(self._rings):
            pen = QPen(QColor(25, 195, 177, 40 if k < 3 else 24), 1.2, Qt.PenStyle.CustomDashLine)
            pen.setDashPattern([2.0, 7.0])
            painter.setPen(pen)
            painter.drawEllipse(CENTER, rx, ry)
        ry_max = max(r[1] for r in self._rings)
        painter.setPen(QPen(QColor(25, 195, 177, 18), 1))
        painter.drawLine(QPointF(CENTER.x() - rx_max, CENTER.y()), QPointF(CENTER.x() + rx_max, CENTER.y()))
        painter.drawLine(QPointF(CENTER.x(), CENTER.y() - ry_max), QPointF(CENTER.x(), CENTER.y() + ry_max))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(160, 190, 255, 55))
        for x, y, size in self._stars:
            painter.drawEllipse(QPointF(x, y), size, size)

    def drawForeground(self, painter: QPainter, rect: QRectF | QRect) -> None:  # noqa: N802
        if self._animate:
            t = time.monotonic()
            rx, ry = self._rings[-1]
            painter.setBrush(Qt.BrushStyle.NoBrush)
            for k in range(2):
                phase = (t / 3.2 + k * 0.5) % 1.0
                painter.setPen(QPen(QColor(25, 195, 177, int(80 * (1 - phase))), 2))
                painter.drawEllipse(CENTER, 40 + (rx - 40) * phase, 30 + (ry - 30) * phase)
            sweep = QConicalGradient(CENTER, -((t * 34) % 360))
            sweep.setColorAt(0.0, QColor(25, 195, 177, 46))
            sweep.setColorAt(0.10, QColor(25, 195, 177, 0))
            sweep.setColorAt(1.0, QColor(25, 195, 177, 0))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(sweep))
            painter.drawEllipse(CENTER, rx, ry)
        self._legend(painter)

    def _legend(self, painter: QPainter) -> None:
        painter.save()
        painter.resetTransform()
        font = QFont()
        font.setPointSizeF(8.0)
        painter.setFont(font)
        rows = [(brand.ROUTER, "Router"), (brand.SELF, "This computer"), (brand.DEVICE, "Device"),
                (brand.EXTERNAL, "Internet")]
        metrics = QFontMetricsF(font)
        x0, y0 = 14.0, self.viewport().height() - 14.0 - 16 * (len(rows) + 3)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(9, 14, 28, 175))
        painter.drawRoundedRect(QRectF(x0 - 8, y0 - 8, 168, 16 * (len(rows) + 3) + 14), 10, 10)
        for i, (color, text) in enumerate(rows):
            y = y0 + i * 16
            painter.setBrush(QColor(color))
            painter.drawEllipse(QPointF(x0 + 5, y + 7), 4.5, 4.5)
            painter.setPen(QColor("#CBD6EA"))
            painter.drawText(QPointF(x0 + 17, y + 7 + metrics.ascent() / 2 - 1), text)
            painter.setPen(Qt.PenStyle.NoPen)
        y = y0 + len(rows) * 16
        pen = QPen(QColor(25, 195, 177, 200), 1.4, Qt.PenStyle.CustomDashLine)
        pen.setDashPattern([3.0, 4.0])
        painter.setPen(pen)
        painter.drawLine(QPointF(x0, y + 7), QPointF(x0 + 11, y + 7))
        painter.setPen(QColor("#CBD6EA"))
        painter.drawText(QPointF(x0 + 17, y + 11), "inferred link")
        painter.setPen(QPen(QColor(127, 178, 255), 2))
        painter.drawLine(QPointF(x0, y + 23), QPointF(x0 + 11, y + 23))
        painter.setPen(QColor("#CBD6EA"))
        painter.drawText(QPointF(x0 + 17, y + 27), "observed conversation")
        painter.setPen(QColor(147, 161, 188))
        painter.drawText(QPointF(x0, y + 43), "faded = not seen recently")
        painter.restore()
