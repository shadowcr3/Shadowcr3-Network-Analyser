"""Premium overlays: animated page transitions, toast notifications, the Ctrl+K command palette
and the intro. All custom-painted, all short, and none of them block the UI."""
from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

from PySide6.QtCore import (
    QEasingCurve,
    QEvent,
    QObject,
    QPointF,
    QRectF,
    Qt,
    QTimer,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPaintEvent,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import QDialog, QLineEdit, QStackedWidget, QVBoxLayout, QWidget

from shadowcr3_na import branding as b

from .icons import draw_icon
from .widgets import mix

_AA = QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing
MOTION = True  # tests and reduced-motion setups can switch the transitions off


# ---- page transitions ------------------------------------------------------------------------


class _Veil(QWidget):
    """A snapshot of the page being left; it slides away and fades out over the new one."""

    def __init__(self, parent: QWidget, snapshot: QPixmap) -> None:
        super().__init__(parent)
        self._pm = snapshot
        self._t = 0.0
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setGeometry(parent.rect())

    def set_progress(self, t: float) -> None:
        self._t = t
        self.update()

    def paintEvent(self, _event: QPaintEvent) -> None:  # noqa: N802
        p = QPainter(self)
        p.setOpacity(max(0.0, 1.0 - self._t))
        p.drawPixmap(int(-34 * self._t), 0, self._pm)
        p.end()


class AnimatedStack(QStackedWidget):
    """A QStackedWidget that dissolves between pages."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._veil: _Veil | None = None
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(240)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._step)
        self._anim.finished.connect(self._done)

    def setCurrentIndex(self, index: int) -> None:  # noqa: N802
        if not MOTION or index == self.currentIndex() or not self.isVisible() or self.width() < 80:
            super().setCurrentIndex(index)
            return
        self._done()
        snapshot = self.grab()
        super().setCurrentIndex(index)
        self._veil = _Veil(self, snapshot)
        self._veil.show()
        self._veil.raise_()
        self._anim.start()

    def _step(self, value: Any) -> None:
        if self._veil is not None:
            self._veil.set_progress(float(value))

    def _done(self) -> None:
        self._anim.stop()
        if self._veil is not None:
            self._veil.hide()
            self._veil.deleteLater()
            self._veil = None


# ---- toasts ------------------------------------------------------------------------------------------


class Toast(QWidget):
    """A flat notification card with a small unread marker, an optional action and a life bar."""

    dismissed = Signal(object)

    def __init__(self, title: str, body: str, action: str, callback: Callable[[], None] | None,
                 parent: QWidget, relayout: Callable[[], None], ms: int = 6500) -> None:
        super().__init__(parent)
        self.title, self.body, self.action, self._callback = title, body, action, callback
        self._relayout = relayout
        self._alpha, self.slide, self._life, self._closing = 0.0, 1.0, 0.0, False
        fm = QFontMetrics(self._body_font())
        text_h = fm.boundingRect(0, 0, 292, 400, int(Qt.TextFlag.TextWordWrap), body).height()
        self.setFixedSize(348, 22 + 20 + text_h + (30 if action else 14))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._in = QVariantAnimation(self)
        self._in.setDuration(340)
        self._in.setStartValue(0.0)
        self._in.setEndValue(1.0)
        self._in.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._in.valueChanged.connect(self._enter_step)
        self._life_anim = QVariantAnimation(self)
        self._life_anim.setDuration(ms)
        self._life_anim.setStartValue(0.0)
        self._life_anim.setEndValue(1.0)
        self._life_anim.valueChanged.connect(self._life_step)
        self._life_anim.finished.connect(self.dismiss)
        self._in.start()
        self._life_anim.start()
        self.show()

    @staticmethod
    def _body_font() -> QFont:
        font = QFont()
        font.setPixelSize(12)
        return font

    def _enter_step(self, value: Any) -> None:
        self._alpha, self.slide = float(value), 1.0 - float(value)
        self._relayout()
        self.update()

    def _life_step(self, value: Any) -> None:
        self._life = float(value)
        self.update()

    def _fade_step(self, value: Any) -> None:
        self._alpha = float(value)
        self.update()

    def _finish(self) -> None:
        self.dismissed.emit(self)
        self.deleteLater()

    def dismiss(self) -> None:
        if self._closing:
            return
        self._closing = True
        self._life_anim.stop()
        out = QVariantAnimation(self)
        out.setDuration(200)
        out.setStartValue(1.0)
        out.setEndValue(0.0)
        out.valueChanged.connect(self._fade_step)
        out.finished.connect(self._finish)
        out.start()

    def mousePressEvent(self, _event: QMouseEvent) -> None:  # noqa: N802
        if self._callback is not None:
            self._callback()
        self.dismiss()

    def paintEvent(self, _event: QPaintEvent) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHints(_AA)
        p.setOpacity(self._alpha)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        p.setBrush(QColor(b.NOTIFY_BG))
        p.setPen(QPen(QColor(b.NOTIFY_BORDER), 1))
        p.drawRoundedRect(r, 10, 10)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(b.UNREAD))
        p.drawRoundedRect(QRectF(r.left() + 1, r.top() + 10, 3, r.height() - 20), 1.5, 1.5)
        title = QFont()
        title.setPixelSize(13)
        title.setBold(True)
        p.setFont(title)
        p.setPen(QColor(b.TEXT))
        p.drawText(QRectF(20, 12, 310, 20), int(Qt.AlignmentFlag.AlignVCenter), self.title)
        p.setFont(self._body_font())
        p.setPen(QColor(b.TEXT_2))
        p.drawText(QRectF(20, 34, 300, self.height() - 60),
                   int(Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap), self.body)
        if self.action:
            act = QFont()
            act.setPixelSize(12)
            act.setBold(True)
            p.setFont(act)
            p.setPen(QColor(b.ACCENT_TEXT))
            p.drawText(QRectF(20, self.height() - 30, 310, 20),
                       int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight),
                       self.action + "  >")
        p.setPen(QPen(QColor(b.ACCENT_MUTED), 2))
        end = 18 + (self.width() - 36) * (1 - self._life)
        p.drawLine(QPointF(18, self.height() - 4), QPointF(end, self.height() - 4))
        p.end()


class ToastManager(QObject):
    MAX = 3

    def __init__(self, host: QWidget) -> None:
        super().__init__(host)
        self._host = host
        self._toasts: list[Toast] = []
        host.installEventFilter(self)

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:  # noqa: N802
        if obj is self._host and event.type() == QEvent.Type.Resize:
            self.layout()
        return False

    def show(self, title: str, body: str, action: str = "",
             callback: Callable[[], None] | None = None, ms: int = 6500) -> Toast:
        while len(self._toasts) >= self.MAX:
            old = self._toasts.pop(0)
            old.hide()
            old.deleteLater()
        toast = Toast(title, body, action, callback, self._host, self.layout, ms)
        toast.dismissed.connect(self._remove)
        self._toasts.append(toast)
        self.layout()
        toast.raise_()
        return toast

    def _remove(self, toast: Toast) -> None:
        if toast in self._toasts:
            self._toasts.remove(toast)
        self.layout()

    @property
    def toasts(self) -> list[Toast]:
        return list(self._toasts)

    def layout(self) -> None:
        y = self._host.height() - 20
        for toast in reversed(self._toasts):
            y -= toast.height()
            toast.move(self._host.width() - toast.width() - 22 + int(toast.slide * 46), y)
            y -= 10


# ---- command palette ------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Entry:
    title: str
    subtitle: str
    kind: str  # an icon name: map, assets, packets, alerts, recon, investigations, integrations
    action: Callable[[], None]
    keywords: str = ""


def rank(query: str, entries: Sequence[Entry], limit: int = 40) -> list[Entry]:
    """Every word must match; titles that start with a word beat titles that contain it."""
    tokens = query.lower().split()
    if not tokens:
        return list(entries[:limit])
    scored: list[tuple[int, str, Entry]] = []
    for e in entries:
        title = e.title.lower()
        hay = f"{title} {e.subtitle.lower()} {e.keywords.lower()}"
        if all(t in hay for t in tokens):
            score = sum(30 if title.startswith(t) else 20 if t in title else 5 for t in tokens)
            scored.append((-score, title, e))
    scored.sort(key=lambda row: (row[0], row[1]))
    return [e for _, _, e in scored[:limit]]


class _ResultList(QWidget):
    chosen = Signal(int)
    ROW = 48

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.entries: list[Entry] = []
        self.index = 0
        self.setMouseTracking(True)

    def set_entries(self, entries: list[Entry]) -> None:
        self.entries, self.index = entries, 0
        self.setFixedHeight(max(self.ROW, min(len(entries), 7) * self.ROW))
        self.update()

    def step(self, delta: int) -> None:
        if self.entries:
            self.index = (self.index + delta) % len(self.entries)
            self.update()

    def _first(self) -> int:
        visible = max(1, self.height() // self.ROW)
        if self.index < visible:
            return 0
        return max(0, min(self.index - visible + 1, len(self.entries) - visible))

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        row = int(event.position().y() // self.ROW) + self._first()
        if 0 <= row < len(self.entries) and row != self.index:
            self.index = row
            self.update()

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        row = int(event.position().y() // self.ROW) + self._first()
        if 0 <= row < len(self.entries):
            self.chosen.emit(row)

    def paintEvent(self, _event: QPaintEvent) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHints(_AA)
        if not self.entries:
            font = QFont()
            font.setPixelSize(13)
            p.setFont(font)
            p.setPen(QColor(b.MUTED))
            p.drawText(self.rect(), int(Qt.AlignmentFlag.AlignCenter),
                       "Nothing matches. Try a device name, IP or tool.")
            p.end()
            return
        first = self._first()
        for i, e in enumerate(self.entries[first:first + 7]):
            top = i * self.ROW
            active = first + i == self.index
            if active:
                p.setPen(QPen(QColor(b.ACCENT_MUTED), 1))
                p.setBrush(QColor(b.NAV_SELECTED))
                p.drawRoundedRect(QRectF(2, top + 3, self.width() - 4, self.ROW - 6), 11, 11)
            color = b.ACCENT_HOVER if active else b.MUTED
            icon = draw_icon(e.kind, color, 22)
            p.drawPixmap(QPointF(18, top + (self.ROW - 22) / 2), icon.pixmap(22, 22))
            font = QFont()
            font.setPixelSize(14)
            font.setBold(active)
            p.setFont(font)
            p.setPen(QColor(b.TEXT) if active else QColor(b.TEXT_2))
            p.drawText(QRectF(54, top + 6, self.width() - 80, 20),
                       int(Qt.AlignmentFlag.AlignVCenter), e.title)
            small = QFont()
            small.setPixelSize(11)
            p.setFont(small)
            p.setPen(QColor(b.MUTED))
            p.drawText(QRectF(54, top + 25, self.width() - 80, 16),
                       int(Qt.AlignmentFlag.AlignVCenter), e.subtitle)
        p.end()


class CommandPalette(QDialog):
    """Ctrl+K: type to jump to any tool, device, alert or investigation, or to run an action."""

    def __init__(self, entries_fn: Callable[[], list[Entry]], parent: QWidget) -> None:
        super().__init__(parent, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self._entries_fn = entries_fn
        self._all: list[Entry] = []
        self.search = QLineEdit(self)
        self.search.setPlaceholderText("Jump to a tool, device, alert or action...")
        self.search.setStyleSheet(
            f"QLineEdit{{background:transparent;border:none;color:{b.TEXT};font-size:18px;"
            f"selection-background-color:{b.NAV_SELECTED};selection-color:{b.TEXT};padding:6px 4px}}")
        self.results = _ResultList(self)
        self.results.chosen.connect(self._run)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 24, 26, 56)
        layout.setSpacing(8)
        layout.addWidget(self.search)
        layout.addSpacing(10)
        layout.addWidget(self.results)
        self.setFixedWidth(660)
        self.search.textChanged.connect(self._refilter)
        self.search.installEventFilter(self)
        self._fade = QVariantAnimation(self)
        self._fade.setDuration(150)
        self._fade.setStartValue(0.0)
        self._fade.setEndValue(1.0)
        self._fade.valueChanged.connect(self._set_opacity)

    def _set_opacity(self, value: Any) -> None:
        self.setWindowOpacity(float(value))

    @property
    def shown_entries(self) -> list[Entry]:
        return self.results.entries

    def open_over(self, window: QWidget) -> None:
        self._all = self._entries_fn()
        self.search.clear()
        self._refilter("")
        self.adjustSize()
        geo = window.geometry()
        self.move(geo.x() + (geo.width() - self.width()) // 2, geo.y() + 70)
        self.setWindowOpacity(0.0)
        self.show()
        self.search.setFocus()
        self._fade.start()

    def _refilter(self, text: str) -> None:
        self.results.set_entries(rank(text, self._all))
        self.adjustSize()

    def _run(self, row: int) -> None:
        if 0 <= row < len(self.results.entries):
            entry = self.results.entries[row]
            self.close()
            QTimer.singleShot(0, entry.action)

    def run_selected(self) -> None:
        self._run(self.results.index)

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:  # noqa: N802
        if obj is self.search and isinstance(event, QKeyEvent) and event.type() == QEvent.Type.KeyPress:
            key = event.key()
            if key in (Qt.Key.Key_Down, Qt.Key.Key_Tab):
                self.results.step(1)
                return True
            if key in (Qt.Key.Key_Up, Qt.Key.Key_Backtab):
                self.results.step(-1)
                return True
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                self.run_selected()
                return True
        return False

    def paintEvent(self, _event: QPaintEvent) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHints(_AA)
        card = QRectF(self.rect()).adjusted(14, 12, -14, -22)
        for i in range(6):  # a quiet drop shadow
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(0, 0, 0, 14))
            p.drawRoundedRect(card.adjusted(-i, -i + 4, i, i + 4), 12 + i, 12 + i)
        p.setBrush(QColor(b.ELEVATED))
        p.setPen(QPen(QColor(b.LINE_STRONG), 1))
        p.drawRoundedRect(card, 12, 12)
        line_y = card.top() + 62
        p.setPen(QPen(QColor(b.DIVIDER), 1))
        p.drawLine(QPointF(card.left() + 22, line_y), QPointF(card.right() - 22, line_y))
        hint = QFont()
        hint.setPixelSize(10)
        p.setFont(hint)
        p.setPen(QColor(b.MUTED))
        p.drawText(QRectF(card.left() + 22, card.bottom() - 24, card.width() - 44, 18),
                   int(Qt.AlignmentFlag.AlignVCenter),
                   "Up / Down to choose     Enter to open     Esc to close")
        p.end()


class IntroVeil(QWidget):
    finished = Signal()

    def __init__(self, parent: QWidget, ms: int = 1700) -> None:
        super().__init__(parent)
        self._t = 0.0
        self.setGeometry(parent.rect())
        parent.installEventFilter(self)
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(ms)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.valueChanged.connect(self._step)
        self._anim.finished.connect(self._end)
        self.raise_()
        self.show()
        self._anim.start()

    def eventFilter(self, obj: QObject, event: QEvent) -> bool: 
        if event.type() == QEvent.Type.Resize and isinstance(obj, QWidget):
            self.setGeometry(obj.rect())
        return False

    def _step(self, value: Any) -> None:
        self._t = float(value)
        self.update()

    def mousePressEvent(self, _event: QMouseEvent) -> None: 
        self._end()

    def _end(self) -> None:
        self._anim.stop()
        self.hide()
        self.finished.emit()
        self.deleteLater()

    def paintEvent(self, _event: QPaintEvent) -> None:  
        t = self._t
        p = QPainter(self)
        p.setRenderHints(_AA)
        lift = 1.0 if t < 0.72 else max(0.0, 1.0 - (t - 0.72) / 0.28)
        p.setOpacity(lift)
        p.fillRect(self.rect(), QColor(b.BG))
        cx, cy = self.width() / 2, self.height() / 2 - 24
        pop = min(1.0, t / 0.22)
        size = 84 * (1 + 2.70158 * (pop - 1) ** 3 + 1.70158 * (pop - 1) ** 2)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(b.ACCENT))
        p.drawRoundedRect(QRectF(cx - size / 2, cy - size / 2, size, size), size * 0.2, size * 0.2)
        mark = QFont()
        mark.setBold(True)
        mark.setPixelSize(max(int(size * 0.34), 4))
        p.setFont(mark)
        p.setPen(QColor(b.TEXT))
        p.drawText(QRectF(cx - size / 2, cy - size / 2, size, size), int(Qt.AlignmentFlag.AlignCenter), "CR3")
        reveal = max(0.0, min(1.0, (t - 0.16) / 0.40))
        word = QFont()
        word.setBold(True)
        word.setPixelSize(34)
        word.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 8)
        p.setFont(word)
        text_w = QFontMetrics(word).horizontalAdvance("SHADOWCR3") + 9 * 8
        p.save()
        p.setClipRect(QRectF(cx - text_w / 2, cy + 56, text_w * reveal, 60))
        p.setPen(QColor(b.TEXT))
        p.drawText(QPointF(cx - text_w / 2, cy + 98), "SHADOW")
        shadow_w = QFontMetrics(word).horizontalAdvance("SHADOW") + 6 * 8
        p.setPen(QColor(b.ACCENT_HOVER))
        p.drawText(QPointF(cx - text_w / 2 + shadow_w, cy + 98), "CR3")
        p.restore()
        tag = max(0.0, min(1.0, (t - 0.42) / 0.22))
        small = QFont()
        small.setPixelSize(13)
        small.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 5)
        p.setFont(small)
        p.setPen(mix(QColor(b.BG), QColor(b.MUTED), tag))
        p.drawText(QRectF(0, cy + 112, self.width(), 24), int(Qt.AlignmentFlag.AlignHCenter),
                   "KNOW YOUR NETWORK")
        line = max(0.0, min(1.0, (t - 0.2) / 0.5))
        p.setPen(QPen(QColor(b.ACCENT), 2))
        p.drawLine(QPointF(cx - 120, cy + 150), QPointF(cx - 120 + 240 * line, cy + 150))
        p.end()
