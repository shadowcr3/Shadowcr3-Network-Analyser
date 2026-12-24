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
    QColor,
    QEnterEvent,
    QFont,
    QFontMetrics,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPaintEvent,
    QPen,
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
RADIUS = 8


def color(hex_: str, alpha: int = 255) -> QColor:
    c = QColor(hex_)
    c.setAlpha(alpha)
    return c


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


def _is_light() -> bool:
    return QColor(theme.current()["bg"]).lightness() > 128

class BrandButton(QPushButton):
    def __init__(self, text: str = "", parent: QWidget | None = None, primary: bool = False,
                 destructive: bool | None = None) -> None:
        super().__init__(text, parent)
        self.setProperty("primary", primary)
        if destructive is None:
            destructive = text.lower().startswith(("delete", "remove"))
        self.setProperty("destructive", destructive)
        self._hover = 0.0
        self._down = False
        self._anim = _animation(self, 120, self._set_hover)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(36)

    def _set_hover(self, value: Any) -> None:
        self._hover = float(value)
        self.update()

    def _animate_to(self, target: float) -> None:
        _glide(self._anim, self._hover, target)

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

    def _colors(self) -> tuple[QColor, QColor, QColor]:
        """(fill, border, text) for the current state."""
        c, h = (theme.DARK if self.property("onDark") else theme.current()), self._hover
        qc = QColor
        if not self.isEnabled():
            return qc(c["surface"]), qc(c["border_subtle"]), qc(c["disabled"])
        if self.property("destructive"):
            fill = mix(qc(c["surface"]), qc(c["nav_selected"]), h)
            return fill, qc(c["accent_muted"]), qc(c["critical"])
        if self.property("primary"):
            fill = qc(c["nav_selected"]) if self._down else mix(qc(c["surface"]), qc(c["surface2"]), h)
            border = mix(qc(c["accent"]), qc(c["accent_hover"]), h)
            return fill, border, qc(c["text"])
        fill = qc(c["nav_selected"]) if self._down else mix(qc(c["surface2"]), qc(c["elevated"]), h)
        return fill, qc(c["border"]), mix(qc(c["text2"]), qc(c["text"]), h)

    def paintEvent(self, _event: QPaintEvent) -> None:  
        p = QPainter(self)
        p.setRenderHints(_AA)
        fill, border, text = self._colors()
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        p.setBrush(fill)
        p.setPen(QPen(border, 1.4 if self.property("primary") else 1.0))
        p.drawRoundedRect(r, RADIUS, RADIUS)
        if self.hasFocus() and self.isEnabled():
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(theme.current()["focus"]), 1.5))
            p.drawRoundedRect(r.adjusted(-1, -1, 1, 1), RADIUS + 1, RADIUS + 1)
        font = QFont(self.font())
        font.setBold(bool(self.property("primary")))
        p.setFont(font)
        p.setPen(text)
        p.drawText(r, int(Qt.AlignmentFlag.AlignCenter), self.text())
        p.end()


class Toggle(QCheckBox):
    def __init__(self, text: str = "", parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self._pos = 1.0 if self.isChecked() else 0.0
        self._anim = _animation(self, 150, self._set_pos)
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
        fill = mix(QColor(c["border_strong"]), QColor(c["accent"]), self._pos)
        if not on:
            fill = QColor(c["border_subtle"])
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(fill)
        p.drawRoundedRect(track, 10, 10)
        knob = QColor(theme.current()["surface"]) if _is_light() else QColor(b.TEXT)
        p.setBrush(knob if on else QColor(c["disabled"]))
        p.drawEllipse(QPointF(track.left() + 10 + 18 * self._pos, track.center().y()), 7.0, 7.0)
        if self.hasFocus():
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(c["focus"]), 1.5))
            p.drawRoundedRect(track.adjusted(-2, -2, 2, 2), 12, 12)
        p.setPen(QColor(c["text"]) if on else QColor(c["disabled"]))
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
        self._anim = _animation(self, 160, self._set_pos)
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
        p.setPen(QPen(QColor(c["focus"] if self.hasFocus() else c["border"]), 1))
        p.setBrush(QColor(c["input"]))
        p.drawRoundedRect(r, RADIUS, RADIUS)
        if not self._items:
            return
        seg = (r.width() - 6) / len(self._items)
        hl = QRectF(r.left() + 3 + seg * self._pos, r.top() + 3, seg, r.height() - 6)
        p.setPen(QPen(QColor(c["accent_muted"]), 1))
        p.setBrush(QColor(c["nav_selected"]))
        p.drawRoundedRect(hl, RADIUS - 2, RADIUS - 2)
        for i, (text, _) in enumerate(self._items):
            font = QFont(self.font())
            font.setBold(i == self._index)
            p.setFont(font)
            p.setPen(mix(QColor(c["text2"]), QColor(c["text"]), 1.0 - min(abs(self._pos - i), 1.0)))
            p.drawText(QRectF(r.left() + 3 + seg * i, r.top(), seg, r.height()),
                       int(Qt.AlignmentFlag.AlignCenter), text)
        p.end()


class StatTile(QWidget):
    def __init__(self, caption: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._caption = caption.upper()
        self._target = "-"
        self._shown = "-"
        self._tone = "normal"
        self._anim = _animation(self, 450, self._tick)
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
        p.setBrush(QColor(b.CARD))
        p.setPen(QPen(QColor(b.LINE), 1))
        p.drawRoundedRect(r, RADIUS, RADIUS)
        tone = {"normal": b.TEXT, "warn": b.WARNING, "ok": b.SUCCESS}[self._tone]
        font = QFont()
        font.setPixelSize(26)
        font.setBold(True)
        p.setFont(font)
        p.setPen(QColor(tone))
        p.drawText(QRectF(14, 6, r.width() - 20, 34), int(Qt.AlignmentFlag.AlignVCenter), self._shown)
        small = QFont()
        small.setPixelSize(9)
        small.setBold(True)
        small.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.2)
        p.setFont(small)
        p.setPen(QColor(b.MUTED))
        p.drawText(QRectF(14, 38, r.width() - 20, 16), int(Qt.AlignmentFlag.AlignVCenter), self._caption)
        p.setPen(QPen(QColor(b.ACCENT), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(14, r.bottom() - 5), QPointF(30, r.bottom() - 5))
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
        p.setPen(Qt.PenStyle.NoPen)
        for i in range(4):
            h = 6 + i * 5
            p.setBrush(QColor(b.TEXT_2) if i < self.lit else QColor(b.LINE))
            p.drawRoundedRect(QRectF(2 + i * 8, self.height() - 2 - h, 5, h), 1.5, 1.5)
        p.end()


class LiveBadge(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = "live"
        self._phase = 1.0
        self._anim = QVariantAnimation(self)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setDuration(1200)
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
            self._phase = 1.0
        self.update()

    def _pulse(self, value: Any) -> None:
        t = float(value)
        self._phase = 0.35 + 0.65 * abs(1 - 2 * t)
        self.update()

    def paintEvent(self, _event: QPaintEvent) -> None:  
        p = QPainter(self)
        p.setRenderHints(_AA)
        hex_ = {"live": b.SUCCESS, "updating": b.WARNING, "offline": b.CRITICAL}[self._state]
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color(hex_, int(255 * self._phase)))
        p.drawEllipse(QPointF(10, 11), 4, 4)
        font = QFont()
        font.setPixelSize(10)
        font.setBold(True)
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.4)
        p.setFont(font)
        p.setPen(QColor(b.TEXT_2))
        p.drawText(QRectF(24, 0, 72, 22), int(Qt.AlignmentFlag.AlignVCenter), self._state.upper())
        p.end()


class HeroPanel(QFrame):
    def paintEvent(self, _event: QPaintEvent) -> None:  
        p = QPainter(self)
        p.setRenderHints(_AA)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setBrush(QColor(b.HEADER))
        p.setPen(QPen(QColor(b.LINE), 1))
        p.drawRoundedRect(r, 10, 10)
        p.setPen(QPen(QColor(b.ACCENT), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(r.left() + 20, r.top() + 1), QPointF(r.left() + 76, r.top() + 1))
        p.end()


class Card(QFrame):
    def paintEvent(self, _event: QPaintEvent) -> None:  
        p = QPainter(self)
        p.setRenderHints(_AA)
        c = theme.current()
        p.setBrush(QColor(c["surface"]))
        p.setPen(QPen(QColor(c["border"]), 1))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 10, 10)
        p.end()


class Backdrop(QWidget):
    """The window background: a flat theme colour."""

    def paintEvent(self, _event: QPaintEvent) -> None:  
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(theme.current()["bg"]))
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
    ROW_H = 44

    def __init__(self, items: list[tuple[str, str]], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._items = list(items)
        self._badges: dict[int, tuple[int, str]] = {}
        self._current = -1
        self._hover = -1
        self._ind = 0.0
        self._anim = _animation(self, 180, self._set_ind)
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
        return _NavItemView(title, draw_icon(kind, b.MUTED, 22))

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
        w, h = self.width(), self.ROW_H
        if self._current >= 0: 
            y = 6 + self._ind * h
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(b.NAV_SELECTED))
            p.drawRoundedRect(QRectF(10, y + 2, w - 20, h - 4), 8, 8)
            p.setBrush(QColor(b.ACCENT))
            p.drawRoundedRect(QRectF(10, y + 10, 3, h - 20), 1.5, 1.5)
        for i, (title, kind) in enumerate(self._items):
            top = 6 + i * h
            active = 1.0 - min(abs(self._ind - i), 1.0) if self._current >= 0 else 0.0
            hover = i == self._hover and i != self._current
            if hover:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(b.RAISED))
                p.drawRoundedRect(QRectF(10, top + 2, w - 20, h - 4), 8, 8)
            text_col = mix(QColor(b.TEXT if hover else b.TEXT_2), QColor(b.TEXT), active)
            icon_col = mix(QColor(b.TEXT_2 if hover else b.MUTED), QColor(b.ACCENT_HOVER), active)
            p.drawPixmap(QPointF(26, top + (h - 22) / 2), draw_icon(kind, icon_col.name(), 22).pixmap(22, 22))
            font = QFont(self.font())
            font.setPixelSize(14)
            font.setBold(active > 0.5)
            p.setFont(font)
            p.setPen(text_col)
            p.drawText(QRectF(58, top, w - 106, h), int(Qt.AlignmentFlag.AlignVCenter), title)
            if i in self._badges:
                value, tone = self._badges[i]
                text = str(value) if value < 100 else "99+"
                badge_font = QFont(self.font())
                badge_font.setPixelSize(10)
                badge_font.setBold(True)
                p.setFont(badge_font)
                bw = max(20, QFontMetrics(badge_font).horizontalAdvance(text) + 12)
                box = QRectF(w - 22 - bw, top + (h - 18) / 2, bw, 18)
                p.setBrush(QColor(b.RAISED))
                p.setPen(QPen(QColor(b.WARNING if tone == "warn" else b.ACCENT_MUTED), 1))
                p.drawRoundedRect(box, 9, 9)
                p.setPen(QColor(b.ACCENT_TEXT))
                p.drawText(box, int(Qt.AlignmentFlag.AlignCenter), text)
        if self.hasFocus() and self._current >= 0:
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(b.FOCUS), 1.2))
            p.drawRoundedRect(QRectF(9, 6 + self._current * h + 1, w - 18, h - 2), 9, 9)
        p.end()


class PillDelegate(QStyledItemDelegate):
    def __init__(self, colors: dict[str, str], parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._colors = {k.lower(): v for k, v in colors.items()}

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index: Any) -> None:
        text = str(index.data(Qt.ItemDataRole.DisplayRole) or "")
        hex_ = self._colors.get(text.lower())
        if hex_ is None:
            super().paint(painter, option, index)
            return
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        opt.text = ""
        style = opt.widget.style() if opt.widget else QApplication.style()
        style.drawControl(QStyle.ControlElement.CE_ItemViewItem, opt, painter, opt.widget)
        fm = QFontMetrics(opt.font)
        rect = QRectF(opt.rect.left() + 8, opt.rect.center().y() - 10, fm.horizontalAdvance(text) + 18, 20)
        col = QColor(hex_)
        painter.save()
        painter.setRenderHints(_AA)
        painter.setPen(QPen(color(hex_, 110), 1))
        painter.setBrush(color(hex_, 30))
        painter.drawRoundedRect(rect, 10, 10)
        font = QFont(opt.font)
        font.setBold(True)
        font.setPointSizeF(max(font.pointSizeF() - 1, 7))
        painter.setFont(font)
        painter.setPen(col.darker(140) if _is_light() else col)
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
        p.setPen(QPen(QColor(c["border"]), 1))
        p.setBrush(QColor(c["surface2"]))
        p.drawEllipse(QPointF(cx, cy), 34, 34)
        p.drawPixmap(QPointF(cx - 17, cy - 17), draw_icon(self._kind, c["muted"], 34).pixmap(34, 34))
        font = QFont(self.font())
        font.setPixelSize(15)
        font.setBold(True)
        p.setFont(font)
        p.setPen(QColor(c["text"]))
        p.drawText(QRectF(0, cy + 46, self.width(), 24), int(Qt.AlignmentFlag.AlignHCenter), self._title)
        small = QFont(self.font())
        small.setPixelSize(12)
        p.setFont(small)
        p.setPen(QColor(c["muted"]))
        p.drawText(QRectF(24, cy + 72, self.width() - 48, 44),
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
