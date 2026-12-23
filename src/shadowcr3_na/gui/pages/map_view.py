from __future__ import annotations

import html
import math
import random
import time
from functools import lru_cache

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
    QPixmap,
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
RADIUS = {"gateway": 30.0, "self": 22.0, "device": 17.0, "external": 12.0}


def _node_color(role: str) -> str:
    from .. import theme
    c = theme.current()
    if c is theme.DARK:
        return {"gateway": "#A99A85", "self": "#9A938B", "device": "#9A938B",
                "external": "#9A938B"}[role]
    return {"gateway": brand.ROUTER, "self": brand.SELF, "device": brand.DEVICE,
            "external": brand.EXTERNAL}[role]


@lru_cache(maxsize=8)
def _node_brushes(role: str) -> tuple[QBrush, QBrush]:
    """Glow and orb gradients per role. They never change, so build them once."""
    r = RADIUS[role]
    color = QColor(_node_color(role))
    rgb = (color.red(), color.green(), color.blue())
    glow = QRadialGradient(0, 0, r * 2.4)
    glow.setColorAt(0, QColor(*rgb, 120 if role == "gateway" else 78))
    glow.setColorAt(1, QColor(*rgb, 0))
    orb = QRadialGradient(-r * 0.3, -r * 0.35, r * 1.4)
    orb.setColorAt(0, color.lighter(160))
    orb.setColorAt(1, color.darker(135))
    return QBrush(glow), QBrush(orb)


@lru_cache(maxsize=1)
def _fonts() -> tuple[QFont, QFont, QFont]:
    plain, bold, small = QFont(), QFont(), QFont()
    plain.setPointSizeF(9.0)
    bold.setPointSizeF(9.0)
    bold.setBold(True)
    small.setPointSizeF(7.5)
    return plain, bold, small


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
        from .. import theme
        c = theme.current()
        color = QColor(c["accent_hover"] if (self.isSelected() or self._view.hovered == n.id) and c is theme.DARK
                       else _node_color(n.role))
        glow, orb = _node_brushes(n.role)
        pop = self._view.pop(n.id)
        if pop <= 0.0:
            return
        if pop < 1.0:
            p.scale(pop, pop)
            p.setOpacity(min(1.0, pop * 1.4) * p.opacity())
        breathe = 1.0 + 0.05 * math.sin(time.monotonic() * 2.2) if n.role == "gateway" else 1.0
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(glow)
        p.drawEllipse(QPointF(0, 0), r * 2.4 * breathe, r * 2.4 * breathe)
        p.setBrush(orb)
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
            p.setPen(QPen(QColor(c["accent_hover"] if c is theme.DARK else "#FFFFFF"), 2.2))
            p.drawEllipse(QPointF(0, 0), r + 4, r + 4)
        self._label(p, r)

    def _glyph(self, p: QPainter, r: float) -> None:
        white = QColor(255, 255, 255, 235)
        role = self.node.role
        if role == "gateway":  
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
        plain, bold, small = _fonts()
        p.setFont(bold if n.role in ("gateway", "self") else plain)
        title = n.label if len(n.label) <= 22 else n.label[:21] + "..."
        box = QRectF(-90, r + 5, 180, 16)
        p.setPen(QColor(0, 0, 0, 150))
        p.drawText(box.translated(0.8, 0.8), int(Qt.AlignmentFlag.AlignHCenter), title)
        p.setPen(QColor("#EAF2FF"))
        p.drawText(box, int(Qt.AlignmentFlag.AlignHCenter), title)
        if n.ip and n.label != n.ip and n.role != "external":
            p.setFont(small)
            p.setPen(QColor(brand.BAND_TEXT))
            p.drawText(QRectF(-90, r + 20, 180, 14), int(Qt.AlignmentFlag.AlignHCenter), n.ip)

    def hoverEnterEvent(self, event: object) -> None: 
        self._view.set_hover(self.node.id)

    def hoverLeaveEvent(self, event: object) -> None: 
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

    @property
    def path(self) -> QPainterPath:
        return self._path

    def boundingRect(self) -> QRectF:
        return self._path.boundingRect().adjusted(-8, -8, 8, 8)

    def shape(self) -> QPainterPath:
        stroker = QPainterPathStroker()
        stroker.setWidth(12)
        return stroker.createStroke(self._path)

    def paint(self, p: QPainter, _option: QStyleOptionGraphicsItem,
              _widget: QWidget | None = None) -> None:
        from .. import theme
        c = theme.current()
        e = self.edge
        fade = min(self._view.pop(e.a), self._view.pop(e.b))
        if fade <= 0.0:
            return
        p.setOpacity(min(1.0, fade) * p.opacity())
        hot = self.isSelected() or self._view.hovered in (e.a, e.b)
        if e.kind == "observed":
            width = 2.0 if e.bytes is None else 1.6 + min(math.log10(e.bytes + 1), 4) * 0.6
            if c is theme.DARK:
                pen = QPen(QColor(c["accent_hover"] if hot else "#55514B"), width)
            else:
                pen = QPen(QColor(127, 178, 255, 255 if hot else 175), width)
        else:
            if c is theme.DARK:
                pen = QPen(QColor(c["accent_hover"] if hot else "#55514B"), 1.4 if not hot else 2.2,
                           Qt.PenStyle.CustomDashLine)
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
        self._timer.setInterval(33)
        self._flows: list[tuple[QPainterPath, float]] = []
        self._pings: dict[str, tuple[QPointF, float]] = {}
        self._known: set[str] = set()
        self._born: dict[str, float] = {}
        self._legend_pm: QPixmap | None = None
        self._timer.timeout.connect(self.viewport().update)
        self._scene.selectionChanged.connect(self._on_selection)

    def show_map(self, wmap: WifiMap, signature: int, force: bool = False) -> bool:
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
        self._flows = []
        for e in wmap.edges:
            if e.a in pos and e.b in pos:
                edge_item = EdgeItem(e, pos[e.a], pos[e.b], self)
                self._scene.addItem(edge_item)
                if e.kind == "observed":
                    self._flows.append((edge_item.path, (len(self._flows) * 0.37) % 1.0))
        now0 = time.monotonic()
        by_distance = sorted(wmap.nodes, key=lambda n: math.dist((pos[n.id].x(), pos[n.id].y()),
                                                                 (CENTER.x(), CENTER.y())))
        for rank, n in enumerate(by_distance):
            self._born.setdefault(n.id, now0 + rank * 0.035)  
        for n in wmap.nodes:
            item = NodeItem(n, self)
            item.setPos(pos[n.id])
            self._scene.addItem(item)
            if n.id == selected:
                item.setSelected(True)
        self._scene.blockSignals(False)
        ids = {n.id for n in wmap.nodes}
        if self._known: 
            for node_id in ids - self._known:
                self._pings[node_id] = (pos[node_id], time.monotonic())
        self._known |= ids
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

    def pop(self, node_id: str) -> float:
        born = self._born.get(node_id)
        if born is None:
            return 1.0
        t = (time.monotonic() - born) / 0.5
        if t >= 1.0:
            return 1.0
        if t <= 0.0:
            return 0.0
        return float(1 + 2.70158 * (t - 1) ** 3 + 1.70158 * (t - 1) ** 2)

    def ping(self, node_id: str) -> None:
        for item in self._scene.items():
            if isinstance(item, NodeItem) and item.node.id == node_id:
                self._pings[node_id] = (item.pos(), time.monotonic())
                return

    def set_hover(self, node_id: str | None) -> None:
        self.hovered = node_id
        self._scene.update()

    def set_animated(self, on: bool) -> None:
        self._animate = on
        self.viewport().update()


    def fit(self) -> None:
        self._auto_fit = True
        self.fitInView(self._bounds, Qt.AspectRatioMode.KeepAspectRatio)

    def _zoom(self, factor: float) -> None:
        scale = self.transform().m11() * factor
        if 0.25 <= scale <= 5:
            self._auto_fit = False
            self.scale(factor, factor)

    def wheelEvent(self, event: QWheelEvent) -> None: 
        self._zoom(1.15 ** (event.angleDelta().y() / 120))

    def keyPressEvent(self, event: QKeyEvent) -> None:  
        key = event.key()
        if key in (Qt.Key.Key_Plus, Qt.Key.Key_Equal):
            self._zoom(1.2)
        elif key == Qt.Key.Key_Minus:
            self._zoom(1 / 1.2)
        elif key == Qt.Key.Key_0:
            self.fit()
        else:
            super().keyPressEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:  
        self.fit()

    def resizeEvent(self, event: QResizeEvent) -> None: 
        super().resizeEvent(event)
        if self._auto_fit:
            self.fit()

    def showEvent(self, event: QShowEvent) -> None:  
        super().showEvent(event)
        if self._animate:
            self._timer.start()

    def hideEvent(self, event: QHideEvent) -> None:  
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


    def drawBackground(self, painter: QPainter, rect: QRectF | QRect) -> None:  
        from .. import theme
        c = theme.current()
        rx_max = max(r[0] for r in self._rings)
        bg = QRadialGradient(CENTER, rx_max * 2.2)
        if c is theme.DARK:
            bg.setColorAt(0.0, QColor("#1B1B19"))
            bg.setColorAt(0.5, QColor("#151513"))
            bg.setColorAt(1.0, QColor("#111110"))
        else:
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
        rx_out, ry_out = self._rings[-1]
        for deg in range(0, 360, 6):  
            a = math.radians(deg)
            long = deg % 30 == 0
            inner = 1.025 + (0.0 if long else 0.012)
            outer = inner + (0.035 if long else 0.014)
            painter.setPen(QPen(QColor(25, 195, 177, 70 if long else 34), 1.2 if long else 1))
            painter.drawLine(
                QPointF(CENTER.x() + rx_out * inner * math.cos(a), CENTER.y() + ry_out * inner * math.sin(a)),
                QPointF(CENTER.x() + rx_out * outer * math.cos(a), CENTER.y() + ry_out * outer * math.sin(a)))
        ry_max = max(r[1] for r in self._rings)
        painter.setPen(QPen(QColor(25, 195, 177, 18), 1))
        painter.drawLine(QPointF(CENTER.x() - rx_max, CENTER.y()), QPointF(CENTER.x() + rx_max, CENTER.y()))
        painter.drawLine(QPointF(CENTER.x(), CENTER.y() - ry_max), QPointF(CENTER.x(), CENTER.y() + ry_max))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(160, 190, 255, 55))
        for x, y, size in self._stars:
            painter.drawEllipse(QPointF(x, y), size, size)

    def drawForeground(self, painter: QPainter, rect: QRectF | QRect) -> None:  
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
            for path, offset in self._flows: 
                for lag, alpha in ((0.0, 235), (0.025, 120), (0.05, 55)):
                    dot = path.pointAtPercent((t * 0.18 + offset - lag) % 1.0)
                    painter.setBrush(QColor(191, 216, 255, alpha))
                    painter.drawEllipse(dot, 2.6 - lag * 14, 2.6 - lag * 14)
            for node_id, (centre, born) in list(self._pings.items()):
                age = t - born
                if age > 1.8:
                    del self._pings[node_id]
                    continue
                grow = age / 1.8
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.setPen(QPen(QColor(61, 220, 151, int(210 * (1 - grow))), 2.4))
                painter.drawEllipse(centre, 16 + 74 * grow, 16 + 74 * grow)
        painter.save()
        painter.resetTransform()
        pm = self._legend_pixmap()
        top = self.viewport().height() - pm.height() / pm.devicePixelRatio() - 10
        painter.drawPixmap(QPointF(10, top), pm)
        painter.restore()

    def _legend_pixmap(self) -> QPixmap:
        dpr = self.devicePixelRatioF()
        if self._legend_pm is None or self._legend_pm.devicePixelRatio() != dpr:
            pm = QPixmap(int(176 * dpr), int(134 * dpr))
            pm.setDevicePixelRatio(dpr)
            pm.fill(Qt.GlobalColor.transparent)
            painter = QPainter(pm)
            painter.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
            self._legend(painter)
            painter.end()
            self._legend_pm = pm
        return self._legend_pm

    def _legend(self, painter: QPainter) -> None:
        from .. import theme
        c = theme.current()
        font = QFont()
        font.setPointSizeF(8.0)
        painter.setFont(font)
        if c is theme.DARK:
            rows = [("#A99A85", "Router"), ("#9A938B", "This computer"), ("#9A938B", "Device"),
                    ("#9A938B", "Internet")]
        else:
            rows = [(brand.ROUTER, "Router"), (brand.SELF, "This computer"), (brand.DEVICE, "Device"),
                    (brand.EXTERNAL, "Internet")]
        metrics = QFontMetricsF(font)
        x0, y0 = 10.0, 10.0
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
