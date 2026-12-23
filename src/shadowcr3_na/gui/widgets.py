from __future__ import annotations

from typing import Any

from PySide6.QtCore import (
    QEasingCurve,
    QEvent,
    QObject,
    QPointF,
    QRect,
    QRectF,
    QSize,
    Qt,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import (
    QBrush,
    QColor,
    QEnterEvent,
    QFont,
    QFontMetrics,
    QKeyEvent,
    QLinearGradient,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPen,
    QPixmap,
    QRadialGradient,
    QResizeEvent,
)
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFrame,
    QPushButton,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTableWidget,
    QWidget,
)

from shadowcr3_na import branding as b

from . import theme
from .icons import draw_icon

_AA = QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing


def mix(a: QColor, c: QColor, t: float) -> QColor:
    t = max(0.0, min(1.0, t))
    return QColor(round(a.red() + (c.red() - a.red()) * t), round(a.green() + (c.green() - a.green()) * t),
                  round(a.blue() + (c.blue() - a.blue()) * t), round(a.alpha() + (c.alpha() - a.alpha()) * t))


def _animation(owner: QObject, ms: int, on_value: Any,
               curve: QEasingCurve.Type = QEasingCurve.Type.OutCubic) -> QVariantAnimation:
    anim = QVariantAnimation(owner)
    anim.setDuration(ms)
    anim.setEasingCurve(curve)
    anim.valueChanged.connect(on_value)
    return anim


def _glide(anim: QVariantAnimation, start: float, end: float) -> None:
    anim.stop()
    anim.setStartValue(float(start))
    anim.setEndValue(float(end))
    anim.start()


def aurora_gradient(x0: float, x1: float) -> QLinearGradient:
    c = theme.current()
    g = QLinearGradient(x0, 0, x1, 0)
    g.setColorAt(0.0, QColor(c["accent"]))
    g.setColorAt(0.5, QColor(c["accent_hover"] if c is theme.DARK else b.VIOLET))
    g.setColorAt(1.0, QColor(c["accent"] if c is theme.DARK else b.GOLD))
    return g


def corner_brackets(p: QPainter, r: QRectF, color: QColor, size: float = 12, width: float = 1.6) -> None:
    p.setPen(QPen(color, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    for x, y, dx, dy in ((r.left(), r.top(), 1, 1), (r.right(), r.top(), -1, 1),
                         (r.left(), r.bottom(), 1, -1), (r.right(), r.bottom(), -1, -1)):
        p.drawLine(QPointF(x, y), QPointF(x + dx * size, y))
        p.drawLine(QPointF(x, y), QPointF(x, y + dy * size))


class AuroraLine(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._shift = 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setDuration(9000)
        self._anim.setLoopCount(-1)
        self._anim.valueChanged.connect(self._drift)
        self.setFixedHeight(2)

    def _drift(self, value: Any) -> None:
        self._shift = float(value)
        self.update()

    def showEvent(self, event: Any) -> None:  
        self._anim.start()
        super().showEvent(event)

    def hideEvent(self, event: Any) -> None:  
        self._anim.stop()
        super().hideEvent(event)

    def paintEvent(self, _event: QPaintEvent) -> None:  
        p = QPainter(self)
        c = theme.current()
        colors = (c["accent"], c["accent_hover"], c["accent"], c["accent_hover"]) if c is theme.DARK else (
            b.ACCENT, b.VIOLET, b.GOLD, b.ACCENT)
        grad = QLinearGradient(-self.width() * self._shift, 0, self.width() * (2 - self._shift), 0)
        for i, hex_ in enumerate(colors):
            grad.setColorAt(i / max(len(colors) - 1, 1), QColor(hex_))
        p.fillRect(self.rect(), QBrush(grad))
        p.end()


class BrandButton(QPushButton):
    """Primary (teal, glowing, with a light sheen) or ghost button; smooth hover; focus ring."""

    def __init__(self, text: str = "", parent: QWidget | None = None, primary: bool = False) -> None:
        super().__init__(text, parent)
        self.setProperty("primary", primary)
        self._hover = 0.0
        self._down = False
        self._sheen = -1.0
        self._anim = _animation(self, 150, self._set_hover)
        self._sheen_anim = _animation(self, 620, self._set_sheen, QEasingCurve.Type.InOutSine)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(36)

    def _set_hover(self, value: Any) -> None:
        self._hover = float(value)
        self.update()

    def _set_sheen(self, value: Any) -> None:
        self._sheen = float(value)
        self.update()

    def _animate_to(self, target: float) -> None:
        _glide(self._anim, self._hover, target)
        if target > 0.5 and self.property("primary") and self.isEnabled():
            _glide(self._sheen_anim, 0.0, 1.0) 

    def enterEvent(self, event: QEnterEvent) -> None:  
        self._animate_to(1.0)
        super().enterEvent(event)

    def leaveEvent(self, event: QEvent) -> None: 
        self._animate_to(0.0)
        super().leaveEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:  
        self._down = True
        self.update()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  
        self._down = False
        self.update()
        super().mouseReleaseEvent(event)

    def sizeHint(self) -> QSize: 
        return QSize(QFontMetrics(self.font()).horizontalAdvance(self.text()) + 34, 36)

    def paintEvent(self, _event: QPaintEvent) -> None:  
        p = QPainter(self)
        p.setRenderHints(_AA)
        c = theme.current()
        r = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        on, h = self.isEnabled(), self._hover
        primary = bool(self.property("primary"))
        accent = QColor(c["accent"])
        if primary:
            base = accent if on else QColor(c["border"])
            if on and h > 0:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(accent.red(), accent.green(), accent.blue(), int(64 * h)))
                p.drawRoundedRect(r.adjusted(-2, -2, 2, 2), 12, 12)
            grad = QLinearGradient(r.topLeft(), r.bottomLeft())
            grad.setColorAt(0, QColor(c["surface"]) if c is theme.DARK else base.lighter(110 + int(14 * h)))
            grad.setColorAt(1, QColor(c["surface2"]) if c is theme.DARK else base.darker(104))
            p.setBrush(QBrush(grad))
            p.setPen(QPen(accent if on else QColor(c["border"]), 1.2))
            text_color = QColor(c["text"]) if c is theme.DARK else (QColor(c["nav"]) if on else QColor(c["muted"]))
        else:
            p.setBrush(mix(QColor(c["surface2"]), accent, 0.10 * h) if on else QColor(c["surface"]))
            p.setPen(QPen(mix(QColor(c["border"]), accent, h) if on else QColor(c["border"]), 1.2))
            text_color = QColor(c["text"]) if on else QColor(c["muted"])
        p.drawRoundedRect(r, 10, 10)
        if primary and on and 0.0 < self._sheen < 1.0:
            x = r.left() + r.width() * (self._sheen * 1.6 - 0.3)
            band = QLinearGradient(x, 0, x + r.width() * 0.2, 0)
            band.setColorAt(0, QColor(255, 255, 255, 0))
            band.setColorAt(0.5, QColor(255, 255, 255, 90))
            band.setColorAt(1, QColor(255, 255, 255, 0))
            clip = QPainterPath()
            clip.addRoundedRect(r, 10, 10)
            p.save()
            p.setClipPath(clip)
            p.fillRect(r, QBrush(band))
            p.restore()
        if self._down and on:
            p.setBrush(QColor(0, 0, 0, 36))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRoundedRect(r, 10, 10)
        if self.hasFocus() and not self._down:
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(255, 255, 255, 150) if primary else accent, 1.4, Qt.PenStyle.DotLine))
            p.drawRoundedRect(r.adjusted(-1.5, -1.5, 1.5, 1.5), 11, 11)
        font = QFont(self.font())
        font.setBold(primary)
        p.setFont(font)
        p.setPen(text_color)
        p.drawText(r, int(Qt.AlignmentFlag.AlignCenter), self.text())
        p.end()


class Toggle(QCheckBox):
    def __init__(self, text: str = "", parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self._pos = 1.0 if self.isChecked() else 0.0
        self._anim = _animation(self, 170, self._set_pos)
        self.toggled.connect(lambda on: _glide(self._anim, self._pos, 1.0 if on else 0.0))
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def _set_pos(self, value: Any) -> None:
        self._pos = float(value)
        self.update()

    def sizeHint(self) -> QSize: 
        return QSize(46 + QFontMetrics(self.font()).horizontalAdvance(self.text()) + 10, 28)

    def hitButton(self, _pos: Any) -> bool:  
        return True

    def paintEvent(self, _event: QPaintEvent) -> None: 
        p = QPainter(self)
        p.setRenderHints(_AA)
        c = theme.current()
        track = QRectF(1, (self.height() - 20) / 2, 38, 20)
        on = self.isEnabled()
        accent = QColor(c["accent"])
        color = mix(QColor(c["border"]), accent, self._pos)
        if not on:
            color.setAlpha(110)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)
        p.drawRoundedRect(track, 10, 10)
        p.setBrush(QColor(255, 255, 255) if on else QColor(200, 200, 205))
        p.drawEllipse(QPointF(track.left() + 10 + 18 * self._pos, track.center().y()), 7.5, 7.5)
        if self.hasFocus():
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(accent, 1.4, Qt.PenStyle.DotLine))
            p.drawRoundedRect(track.adjusted(-2, -2, 2, 2), 12, 12)
        p.setPen(QColor(c["text"]) if on else QColor(c["muted"]))
        p.setFont(self.font())
        p.drawText(QRectF(50, 0, self.width() - 50, self.height()),
                   int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), self.text())
        p.end()


class Segmented(QWidget):
    currentIndexChanged = Signal(int) 

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._items: list[tuple[str, Any]] = []
        self._index = 0
        self._pos = 0.0
        self._anim = _animation(self, 180, self._set_pos)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def _set_pos(self, value: Any) -> None:
        self._pos = float(value)
        self.update()

    def addItem(self, text: str, data: Any = None) -> None: 
        self._items.append((text, data))
        self.updateGeometry()
        self.update()

    def count(self) -> int:
        return len(self._items)

    def currentIndex(self) -> int:  
        return self._index

    def currentData(self) -> Any:  
        return self._items[self._index][1] if self._items else None

    def currentText(self) -> str:  
        return self._items[self._index][0] if self._items else ""

    def findData(self, data: Any) -> int:  
        return next((i for i, (_, d) in enumerate(self._items) if d == data), -1)

    def setCurrentIndex(self, index: int) -> None: 
        if not 0 <= index < len(self._items) or index == self._index:
            return
        _glide(self._anim, self._pos, index)
        self._index = index
        self.currentIndexChanged.emit(index)

    def _seg_width(self) -> float:
        fm = QFontMetrics(self.font())
        return max((fm.horizontalAdvance(t) for t, _ in self._items), default=30) + 26

    def sizeHint(self) -> QSize:  
        return QSize(int(self._seg_width() * max(len(self._items), 1)) + 6, 34)

    def mousePressEvent(self, event: QMouseEvent) -> None:  
        if self._items:
            seg = (self.width() - 6) / len(self._items)
            self.setCurrentIndex(int(max(0, min(len(self._items) - 1, (event.position().x() - 3) // seg))))

    def keyPressEvent(self, event: QKeyEvent) -> None:  
        if event.key() in (Qt.Key.Key_Right, Qt.Key.Key_Down):
            self.setCurrentIndex(self._index + 1)
        elif event.key() in (Qt.Key.Key_Left, Qt.Key.Key_Up):
            self.setCurrentIndex(self._index - 1)
        else:
            super().keyPressEvent(event)

    def paintEvent(self, _event: QPaintEvent) -> None:  
        p = QPainter(self)
        p.setRenderHints(_AA)
        c = theme.current()
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(QColor(c["border"]), 1))
        p.setBrush(QColor(c["input"]))
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        if not self._items:
            return
        seg = (r.width() - 6) / len(self._items)
        hl = QRectF(r.left() + 3 + seg * self._pos, r.top() + 3, seg, r.height() - 6)
        accent = QColor(c["accent"])
        p.setPen(QPen(accent, 1))
        p.setBrush(QColor(accent.red(), accent.green(), accent.blue(), 46))
        p.drawRoundedRect(hl, hl.height() / 2, hl.height() / 2)
        for i, (text, _) in enumerate(self._items):
            font = QFont(self.font())
            font.setBold(i == self._index)
            p.setFont(font)
            p.setPen(mix(QColor(c["muted"]), accent, 1.0 - min(abs(self._pos - i), 1.0)))
            p.drawText(QRectF(r.left() + 3 + seg * i, r.top(), seg, r.height()),
                       int(Qt.AlignmentFlag.AlignCenter), text)
        if self.hasFocus():
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(accent, 1.2, Qt.PenStyle.DotLine))
            p.drawRoundedRect(r.adjusted(-1, -1, 1, 1), r.height() / 2, r.height() / 2)
        p.end()


class StatTile(QWidget):
    """A number with a caption. Whole numbers count up when they change."""

    def __init__(self, caption: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._caption = caption.upper()
        self._target = "-"
        self._shown = "-"
        self._tone = "normal"
        self._anim = _animation(self, 520, self._tick)
        self.setMinimumSize(112, 64)

    @property
    def text(self) -> str:
        return self._target

    def set_tone(self, tone: str) -> None:
        self._tone = tone
        self.update()

    def set_value(self, value: int | str) -> None:
        target = str(value)
        if target == self._target:
            return
        old = self._shown
        self._target = target
        if old.isdigit() and target.isdigit() and old != target:
            self._anim.stop()
            self._anim.setStartValue(float(old))
            self._anim.setEndValue(float(target))
            self._anim.start()
        else:
            self._shown = target
            self.update()

    def _tick(self, value: Any) -> None:
        running = self._anim.state() == QVariantAnimation.State.Running
        self._shown = str(round(float(value))) if running else self._target
        self.update()

    def paintEvent(self, _event: QPaintEvent) -> None:  
        p = QPainter(self)
        p.setRenderHints(_AA)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setBrush(QColor(255, 255, 255, 15))
        p.setPen(QPen(QColor(255, 255, 255, 34), 1))
        p.drawRoundedRect(r, 13, 13)
        c = theme.current()
        accent = QColor(c["accent"])
        color = {"normal": QColor(c["text"]), "warn": QColor(c["warning"]), "ok": accent}[self._tone]
        font = QFont()
        font.setPixelSize(26)
        font.setBold(True)
        p.setFont(font)
        p.setPen(color)
        p.drawText(QRectF(14, 6, r.width() - 20, 34), int(Qt.AlignmentFlag.AlignVCenter), self._shown)
        small = QFont()
        small.setPixelSize(9)
        small.setBold(True)
        small.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.4)
        p.setFont(small)
        p.setPen(QColor(c["secondary"]))
        p.drawText(QRectF(14, 38, r.width() - 20, 16), int(Qt.AlignmentFlag.AlignVCenter), self._caption)
        p.setPen(QPen(QBrush(aurora_gradient(14, 40)), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(14, r.bottom() - 5), QPointF(40, r.bottom() - 5))
        p.end()


class SignalBars(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._percent: int | None = None
        self.setFixedSize(34, 26)

    def set_percent(self, percent: int | None) -> None:
        self._percent = percent
        self.setToolTip("Wi-Fi signal: unknown" if percent is None else f"Wi-Fi signal: {percent}%")
        self.update()

    @property
    def lit(self) -> int:
        if not self._percent:
            return 0
        return 4 if self._percent >= 75 else 3 if self._percent >= 50 else 2 if self._percent >= 25 else 1

    def paintEvent(self, _event: QPaintEvent) -> None:  
        p = QPainter(self)
        p.setRenderHints(_AA)
        accent = QColor(theme.current()["accent"])
        p.setPen(Qt.PenStyle.NoPen)
        for i in range(4):
            h = 6 + i * 5
            p.setBrush(accent if i < self.lit else QColor(255, 255, 255, 40))
            p.drawRoundedRect(QRectF(2 + i * 8, self.height() - 2 - h, 5, h), 2, 2)
        p.end()


class LiveBadge(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = "live"
        self._phase = 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setDuration(1100)
        self._anim.setLoopCount(-1)
        self._anim.valueChanged.connect(self._pulse)
        self.setFixedSize(96, 22)

    @property
    def state(self) -> str:
        return self._state

    def set_state(self, state: str) -> None:
        self._state = state
        if state == "updating":
            self._anim.start()
        else:
            self._anim.stop()
            self._phase = 0.0
        self.update()

    def _pulse(self, value: Any) -> None:
        self._phase = float(value)
        self.update()

    def paintEvent(self, _event: QPaintEvent) -> None:  
        p = QPainter(self)
        p.setRenderHints(_AA)
        c = theme.current()
        accent = QColor(c["accent"])
        color = {"live": accent, "updating": QColor(c["warning"]), "offline": QColor(c["critical"])}[self._state]
        c = QPointF(10, 11)
        if self._state == "updating":
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(color.red(), color.green(), color.blue(), int(110 * (1 - self._phase))))
            p.drawEllipse(c, 4 + 6 * self._phase, 4 + 6 * self._phase)
        p.setBrush(color)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(c, 4, 4)
        font = QFont()
        font.setPixelSize(10)
        font.setBold(True)
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.6)
        p.setFont(font)
        p.setPen(color)
        p.drawText(QRectF(24, 0, 72, 22), int(Qt.AlignmentFlag.AlignVCenter), self._state.upper())
        p.end()


class HeroPanel(QFrame):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._cache: QPixmap | None = None

    def resizeEvent(self, event: QResizeEvent) -> None: 
        self._cache = None
        super().resizeEvent(event)

    def _render(self) -> QPixmap:
        dpr = self.devicePixelRatioF()
        pm = QPixmap(int(self.width() * dpr), int(self.height() * dpr))
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHints(_AA)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        c = theme.current()
        grad = QLinearGradient(r.topLeft(), r.bottomRight())
        grad.setColorAt(0, QColor(c["nav"]))
        grad.setColorAt(1, QColor(c["nav3"]))
        clip = QPainterPath()
        clip.addRoundedRect(r, 16, 16)
        p.setClipPath(clip)
        p.fillRect(r, QBrush(grad))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(160, 190, 255, 22))
        for x in range(14, self.width(), 22):
            for y in range(14, self.height(), 22):
                p.drawEllipse(QPointF(x, y), 0.9, 0.9)
        w, h = self.width(), self.height()
        traces = (((0.62, 0.0), (0.62, 0.34), (0.70, 0.34), (0.70, 0.62), (0.84, 0.62)),
                  ((0.50, 1.0), (0.50, 0.80), (0.58, 0.80), (0.58, 0.55), (0.66, 0.55)),
                  ((0.78, 1.0), (0.78, 0.74), (0.92, 0.74)))
        for trace in traces:
            pts = [QPointF(x * w, y * h) for x, y in trace]
            p.setPen(QPen(QColor(c["accent"]), 1.4))
            for a, d in zip(pts, pts[1:], strict=False):
                p.drawLine(a, d)
            p.setBrush(QColor(25, 195, 177, 90))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(pts[-1], 3, 3)
        shine = QRadialGradient(QPointF(w * 0.12, 0), w * 0.55)
        shine.setColorAt(0, QColor(160, 200, 255, 38))
        shine.setColorAt(1, QColor(160, 200, 255, 0))
        p.fillRect(r, QBrush(shine))
        p.setPen(QPen(QBrush(aurora_gradient(r.left(), r.right())), 2))
        p.drawLine(QPointF(r.left() + 16, r.top() + 1), QPointF(r.right() - 16, r.top() + 1))
        p.setClipping(False)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(38, 52, 90), 1.2))
        p.drawRoundedRect(r, 16, 16)
        corner_brackets(p, r.adjusted(7, 7, -7, -7), QColor(25, 195, 177, 150), 11, 1.5)
        p.end()
        return pm

    def paintEvent(self, _event: QPaintEvent) -> None: 
        if self._cache is None:
            self._cache = self._render()
        p = QPainter(self)
        p.drawPixmap(0, 0, self._cache)
        p.end()


class HudCard(QFrame):
    """A theme-aware card with accent corner brackets."""

    def paintEvent(self, _event: QPaintEvent) -> None:  
        p = QPainter(self)
        p.setRenderHints(_AA)
        c = theme.current()
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setBrush(QColor(c["surface"]))
        p.setPen(QPen(QColor(c["border"]), 1.2))
        p.drawRoundedRect(r, 14, 14)
        corner_brackets(p, r.adjusted(6, 6, -6, -6), QColor(25, 195, 177, 170), 10, 1.5)
        p.end()


class Backdrop(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._cache: QPixmap | None = None
        self._key: tuple[int, int, str] | None = None

    def paintEvent(self, _event: QPaintEvent) -> None:  
        c = theme.current()
        key = (self.width(), self.height(), c["bg"])
        if self._cache is None or self._key != key:
            pm = QPixmap(self.size())
            pm.fill(QColor(c["bg"]))
            q = QPainter(pm)
            q.setRenderHints(_AA)
            dark = QColor(c["bg"]).lightness() < 128
            q.setPen(Qt.PenStyle.NoPen)
            q.setBrush(QColor(160, 190, 255, 14) if dark else QColor(30, 50, 90, 16))
            for x in range(12, self.width(), 24):
                for y in range(12, self.height(), 24):
                    q.drawEllipse(QPointF(x, y), 0.9, 0.9)
            centre = QPointF(self.width() / 2, self.height() / 2)
            vignette = QRadialGradient(centre, max(self.width(), self.height()) * 0.7)
            vignette.setColorAt(0.55, QColor(0, 0, 0, 0))
            vignette.setColorAt(1.0, QColor(0, 0, 0, 60 if dark else 14))
            q.fillRect(pm.rect(), QBrush(vignette))
            q.end()
            self._cache, self._key = pm, key
        p = QPainter(self)
        p.drawPixmap(0, 0, self._cache)
        p.end()


class _NavItemView:
    def __init__(self, text: str, icon: Any) -> None:
        self._text, self._icon = text, icon

    def text(self) -> str:
        return self._text

    def icon(self) -> Any:
        return self._icon


class NavRail(QWidget):
    currentRowChanged = Signal(int)  
    ROW_H = 46

    def __init__(self, items: list[tuple[str, str]], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._items = list(items)
        self._badges: dict[int, tuple[int, str]] = {}
        self._current = -1
        self._hover = -1
        self._ind = 0.0
        self._anim = _animation(self, 200, self._set_ind)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName("Workspaces")
        self.setMinimumHeight(self.ROW_H * len(items) + 12)

    def _set_ind(self, value: Any) -> None:
        self._ind = float(value)
        self.update()

    def count(self) -> int:
        return len(self._items)

    def item(self, index: int) -> _NavItemView:
        title, kind = self._items[index]
        return _NavItemView(title, draw_icon(kind, b.BAND_TEXT, 22))

    def currentRow(self) -> int:  
        return self._current

    def setCurrentRow(self, row: int) -> None:  
        if not 0 <= row < len(self._items) or row == self._current:
            return
        first = self._current < 0
        self._current = row
        if first:
            self._ind = float(row)
            self.update()
        else:
            _glide(self._anim, self._ind, row)
        self.currentRowChanged.emit(row)

    def set_badge(self, row: int, value: int, tone: str = "accent") -> None:
        if value > 0:
            self._badges[row] = (value, tone)
        else:
            self._badges.pop(row, None)
        self.update()

    def badge(self, row: int) -> int:
        return self._badges.get(row, (0, ""))[0]

    def _row_at(self, y: float) -> int:
        row = int((y - 6) // self.ROW_H)
        return row if 0 <= row < len(self._items) else -1

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  
        row = self._row_at(event.position().y())
        if row != self._hover:
            self._hover = row
            self.setCursor(Qt.CursorShape.PointingHandCursor if row >= 0 else Qt.CursorShape.ArrowCursor)
            self.update()

    def leaveEvent(self, event: QEvent) -> None:  
        self._hover = -1
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None: 
        row = self._row_at(event.position().y())
        if row >= 0:
            self.setCurrentRow(row)
            self.setFocus()

    def keyPressEvent(self, event: QKeyEvent) -> None:  
        step = {Qt.Key.Key_Down: 1, Qt.Key.Key_Up: -1}.get(Qt.Key(event.key()))
        if step:
            self.setCurrentRow(max(0, min(len(self._items) - 1, self._current + step)))
        elif event.key() == Qt.Key.Key_Home:
            self.setCurrentRow(0)
        elif event.key() == Qt.Key.Key_End:
            self.setCurrentRow(len(self._items) - 1)
        else:
            super().keyPressEvent(event)

    def paintEvent(self, _event: QPaintEvent) -> None: 
        p = QPainter(self)
        p.setRenderHints(_AA)
        c = theme.current()
        accent = QColor(c["accent"])
        w, h = self.width(), self.ROW_H
        if self._current >= 0:  
            y = 6 + self._ind * h
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(c["selected_nav"]))
            p.drawRoundedRect(QRectF(12, y + 2, w - 24, h - 4), 11, 11)
            bar = QLinearGradient(0, y + 11, 0, y + h - 11)
            bar.setColorAt(0, accent)
            bar.setColorAt(1, QColor(c["accent_hover"]))
            p.setBrush(QBrush(bar))
            p.drawRoundedRect(QRectF(12, y + 11, 3.5, h - 22), 2, 2)
        for i, (title, kind) in enumerate(self._items):
            top = 6 + i * h
            active = 1.0 - min(abs(self._ind - i), 1.0) if self._current >= 0 else 0.0
            if i == self._hover and i != self._current:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(255, 255, 255, 13))
                p.drawRoundedRect(QRectF(12, top + 2, w - 24, h - 4), 11, 11)
            color = mix(QColor(c["text"]) if i == self._hover else QColor(c["band"]), accent, active)
            icon = draw_icon(kind, color.name(), 22)
            p.drawPixmap(QPointF(28, top + (h - 22) / 2), icon.pixmap(22, 22))
            font = QFont(self.font())
            font.setPixelSize(14)
            font.setBold(active > 0.5)
            p.setFont(font)
            p.setPen(color)
            p.drawText(QRectF(62, top, w - 110, h), int(Qt.AlignmentFlag.AlignVCenter), title)
            if i in self._badges:
                value, tone = self._badges[i]
                text = str(value) if value < 100 else "99+"
                badge_font = QFont(self.font())
                badge_font.setPixelSize(10)
                badge_font.setBold(True)
                p.setFont(badge_font)
                bw = max(20, QFontMetrics(badge_font).horizontalAdvance(text) + 12)
                box = QRectF(w - 24 - bw, top + (h - 18) / 2, bw, 18)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(c["warning"]) if tone == "warn" else accent)
                p.drawRoundedRect(box, 9, 9)
                p.setPen(QColor(c["nav"]))
                p.drawText(box, int(Qt.AlignmentFlag.AlignCenter), text)
        if self.hasFocus() and self._current >= 0:
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(accent, 1.2, Qt.PenStyle.DotLine))
            p.drawRoundedRect(QRectF(11, 6 + self._current * h + 1, w - 22, h - 2), 12, 12)
        p.end()


class PillDelegate(QStyledItemDelegate):
    """Draws recognised cell values (High, UNCERTAIN, yes ...) as coloured pills."""

    def __init__(self, colors: dict[str, str], parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._colors = {k.lower(): v for k, v in colors.items()}

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index: Any) -> None:
        text = str(index.data(Qt.ItemDataRole.DisplayRole) or "")
        color = self._colors.get(text.lower())
        if color is None:
            super().paint(painter, option, index)
            return
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        opt.text = ""
        style = opt.widget.style() if opt.widget else QApplication.style()
        style.drawControl(QStyle.ControlElement.CE_ItemViewItem, opt, painter, opt.widget)
        fm = QFontMetrics(opt.font)
        rect = QRectF(opt.rect.left() + 8, opt.rect.center().y() - 10, fm.horizontalAdvance(text) + 18, 20)
        col = QColor(color)
        painter.save()
        painter.setRenderHints(_AA)
        painter.setPen(QPen(QColor(col.red(), col.green(), col.blue(), 130), 1))
        painter.setBrush(QColor(col.red(), col.green(), col.blue(), 40))
        painter.drawRoundedRect(rect, 10, 10)
        font = QFont(opt.font)
        font.setBold(True)
        font.setPointSizeF(max(font.pointSizeF() - 1, 7))
        painter.setFont(font)
        painter.setPen(col)
        painter.drawText(rect, int(Qt.AlignmentFlag.AlignCenter), text)
        painter.restore()

    def sizeHint(self, option: QStyleOptionViewItem, index: Any) -> QSize:  
        base = super().sizeHint(option, index)
        return QSize(base.width() + 20, max(base.height(), 28))


class EmptyOverlay(QWidget):
    def __init__(self, kind: str, title: str, hint: str, parent: QWidget) -> None:
        super().__init__(parent)
        self._kind, self._title, self._hint = kind, title, hint
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def paintEvent(self, _event: QPaintEvent) -> None:  
        p = QPainter(self)
        p.setRenderHints(_AA)
        c = theme.current()
        cx, cy = self.width() / 2, self.height() / 2 - 22
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(25, 195, 177, 22))
        p.drawEllipse(QPointF(cx, cy), 38, 38)
        p.drawPixmap(QPointF(cx - 17, cy - 17), draw_icon(self._kind, theme.current()["accent"], 34).pixmap(34, 34))
        font = QFont(self.font())
        font.setPixelSize(15)
        font.setBold(True)
        p.setFont(font)
        p.setPen(QColor(c["text"]))
        p.drawText(QRectF(0, cy + 48, self.width(), 24), int(Qt.AlignmentFlag.AlignHCenter), self._title)
        small = QFont(self.font())
        small.setPixelSize(12)
        p.setFont(small)
        p.setPen(QColor(c["muted"]))
        p.drawText(QRectF(24, cy + 74, self.width() - 48, 44),
                   int(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap),
                   self._hint)
        p.end()


class _Resizer(QObject):
    def __init__(self, overlay: QWidget, viewport: QWidget) -> None:
        super().__init__(overlay)
        self._overlay, self._viewport = overlay, viewport

    def eventFilter(self, _obj: QObject, event: QEvent) -> bool:  
        if event.type() == QEvent.Type.Resize:
            self._overlay.setGeometry(QRect(0, 0, self._viewport.width(), self._viewport.height()))
        return False


def attach_empty_state(table: QTableWidget, kind: str, title: str, hint: str) -> EmptyOverlay:
    overlay = EmptyOverlay(kind, title, hint, table.viewport())
    table.viewport().installEventFilter(_Resizer(overlay, table.viewport()))
    overlay.setGeometry(table.viewport().rect())
    table._empty_overlay = overlay  
    overlay.setVisible(table.rowCount() == 0)
    return overlay


def sync_empty(table: QTableWidget) -> None:
    overlay = getattr(table, "_empty_overlay", None)
    if overlay is not None:
        overlay.setGeometry(table.viewport().rect())
        overlay.setVisible(table.rowCount() == 0)
        overlay.raise_()
