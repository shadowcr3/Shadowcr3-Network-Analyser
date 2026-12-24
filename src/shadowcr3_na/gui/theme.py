from __future__ import annotations

from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import QApplication

from shadowcr3_na import branding as b

THEMES = ("system", "light", "dark")

DARK = dict(
    bg=b.BG, sidebar=b.SIDEBAR, header=b.HEADER, surface=b.CARD, surface2=b.RAISED, elevated=b.ELEVATED,
    input=b.INPUT, border=b.LINE, border_subtle=b.LINE_SUBTLE, border_strong=b.LINE_STRONG,
    text=b.TEXT, text2=b.TEXT_2, muted=b.MUTED, disabled=b.DISABLED, inverse=b.INVERSE,
    accent=b.ACCENT, accent_hover=b.ACCENT_HOVER, accent_pressed=b.ACCENT_PRESSED,
    accent_muted=b.ACCENT_MUTED, accent_text=b.ACCENT_TEXT, nav_selected=b.NAV_SELECTED, focus=b.FOCUS,
    hover=b.RAISED, sel=b.NAV_SELECTED, critical=b.CRITICAL, warning=b.WARNING, info=b.INFO,
    success=b.SUCCESS)
LIGHT = dict(
    DARK, bg="#F2EFEC", surface="#FFFFFF", surface2="#E9E5E1", elevated="#DDD7D1", input="#FFFFFF",
    border="#CFC8C1", border_subtle="#E2DDD8", border_strong="#B5ADA5", text="#1F1D1B", text2="#57534E",
    muted="#6B665F", disabled="#A39C95", inverse="#FFFFFF", accent_hover="#9E4F43", accent_pressed="#8A4339",
    accent_muted="#D9B3AC", accent_text="#8A4339", nav_selected="#F1DEDA", focus="#B65D50", hover="#EFEBE7",
    sel="#F1DEDA", critical="#B3403C", warning="#9A6A1F", info="#4F7480", success="#3F7A55")


_current: dict[str, str] = DARK

UI_FONTS = ("Segoe UI Variable Display", "Segoe UI", "SF Pro Display", "Inter", "Helvetica Neue",
            "Noto Sans", "DejaVu Sans")
MONO_FONTS = ("Cascadia Mono", "JetBrains Mono", "SF Mono", "Consolas", "Menlo", "DejaVu Sans Mono")


def current() -> dict[str, str]:
    return _current


def _first_available(candidates: tuple[str, ...]) -> str | None:
    from PySide6.QtGui import QFontDatabase

    have = set(QFontDatabase.families())
    return next((f for f in candidates if f in have), None)


def mono_font(point_size: float = 0.0) -> QFont:
    font = QFont(_first_available(MONO_FONTS) or "monospace")
    font.setStyleHint(QFont.StyleHint.Monospace)
    if point_size:
        font.setPointSizeF(point_size)
    return font


def stylesheet(c: dict[str, str]) -> str:
    return f"""
QFrame#sidebar {{ background: {b.SIDEBAR}; border-right: 1px solid {b.DIVIDER}; }}
QLabel#sidebarNote {{ color: {b.MUTED}; font-size: 8pt; padding: 0 18px 14px 18px; }}
QLabel#h1 {{ font-size: 21pt; font-weight: 700; color: {c['text']}; }}
QLabel#h2 {{ font-size: 13pt; font-weight: 700; color: {c['text']}; }}
QLabel#sub {{ color: {c['text2']}; }}
QLabel#muted {{ color: {c['muted']}; }}
QLabel#kv {{ color: {c['muted']}; font-size: 8pt; }}
QLabel#badge {{ border-radius: 8px; padding: 2px 10px; font-weight: 700; font-size: 8pt;
    background: {c['surface2']}; color: {c['text2']}; border: 1px solid {c['border']}; }}
QPushButton {{ background: {c['surface2']}; color: {c['text2']}; border: 1px solid {c['border']};
    border-radius: 8px; padding: 7px 14px; }}
QPushButton:hover {{ background: {c['elevated']}; color: {c['text']}; }}
QPushButton:pressed {{ background: {c['nav_selected']}; }}
QPushButton:disabled {{ color: {c['disabled']}; background: {c['surface']}; border-color: {c['border_subtle']}; }}
QLineEdit, QComboBox, QSpinBox, QPlainTextEdit, QTextEdit {{ background: {c['input']}; color: {c['text']};
    border: 1px solid {c['border']}; border-radius: 8px; padding: 6px 9px;
    selection-background-color: {c['nav_selected']}; selection-color: {c['text']}; }}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QPlainTextEdit:focus, QTextEdit:focus {{
    border-color: {c['focus']}; }}
QLineEdit:disabled, QComboBox:disabled {{ color: {c['disabled']}; }}
QComboBox QAbstractItemView {{ background: {c['elevated']}; color: {c['text']}; border: 1px solid {c['border_strong']};
    selection-background-color: {c['nav_selected']}; selection-color: {c['text']}; }}
QTableView, QTableWidget, QListWidget {{ background: {c['surface']}; color: {c['text']};
    gridline-color: transparent; border: 1px solid {c['border']}; border-radius: 8px;
    selection-background-color: {c['sel']}; selection-color: {c['text']}; outline: 0; }}
QTableView::item, QTableWidget::item, QListWidget::item {{ border-bottom: 1px solid {c['border_subtle']}; padding: 3px 4px; }}
QTableView::item:hover, QTableWidget::item:hover, QListWidget::item:hover {{ background: {c['hover']}; }}
QTableView::item:selected, QTableWidget::item:selected, QListWidget::item:selected {{
    background: {c['sel']}; color: {c['text']}; }}
QHeaderView::section {{ background: {c['surface2']}; color: {c['text2']}; padding: 7px 9px; border: none;
    border-bottom: 1px solid {c['border']}; font-weight: 700; }}
QCheckBox {{ spacing: 8px; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border-radius: 4px; border: 1px solid {c['border_strong']};
    background: {c['input']}; }}
QCheckBox::indicator:checked {{ background: {c['accent']}; border-color: {c['accent']}; }}
QProgressBar {{ border: none; background: {c['surface2']}; border-radius: 2px; max-height: 4px; }}
QProgressBar::chunk {{ background: {c['accent']}; border-radius: 2px; }}
QScrollBar:vertical {{ width: 10px; background: transparent; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {c['border_strong']}; border-radius: 4px; min-height: 28px; }}
QScrollBar:horizontal {{ height: 10px; background: transparent; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {c['border_strong']}; border-radius: 4px; min-width: 28px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QToolTip {{ background: {b.TOOLTIP}; color: {b.TEXT}; border: 1px solid {b.LINE_STRONG}; padding: 6px; }}
QMenuBar {{ background: {b.HEADER}; color: {b.TEXT_2}; }}
QMenuBar::item:selected {{ background: {b.RAISED}; color: {b.TEXT}; }}
QMenu {{ background: {c['elevated']}; color: {c['text']}; border: 1px solid {c['border_strong']}; }}
QMenu::item:selected {{ background: {c['nav_selected']}; color: {c['text']}; }}
QStatusBar {{ background: {b.HEADER}; color: {b.MUTED}; }}
QMessageBox, QDialog {{ background: {c['surface']}; color: {c['text']}; }}
QSplitter::handle {{ background: transparent; }}
"""


def is_dark(app: QApplication) -> bool:
    return app.palette().color(QPalette.ColorRole.Window).lightness() < 128


def apply_theme(app: QApplication, name: str) -> None:
    if name not in THEMES:
        raise ValueError(f"theme must be one of {THEMES}")
    app.setStyleSheet("")
    app.setStyle("Fusion")
    base = app.style().standardPalette()
    dark = name == "dark" or (name == "system" and base.color(QPalette.ColorRole.Window).lightness() < 128)
    global _current
    c = _current = DARK if dark else LIGHT
    pal = QPalette(base)
    for role, key in ((QPalette.ColorRole.Window, "bg"), (QPalette.ColorRole.Base, "surface"),
                      (QPalette.ColorRole.AlternateBase, "surface2"), (QPalette.ColorRole.Button, "surface2"),
                      (QPalette.ColorRole.WindowText, "text"), (QPalette.ColorRole.Text, "text"),
                      (QPalette.ColorRole.ButtonText, "text"), (QPalette.ColorRole.Mid, "border"),
                      (QPalette.ColorRole.ToolTipBase, "surface"), (QPalette.ColorRole.ToolTipText, "text")):
        pal.setColor(role, QColor(c[key]))
    pal.setColor(QPalette.ColorRole.Highlight, QColor(c["nav_selected"]))
    pal.setColor(QPalette.ColorRole.HighlightedText, QColor(c["text"]))
    app.setPalette(pal)
    app.setStyleSheet(stylesheet(c))
    font = app.font()
    family = _first_available(UI_FONTS)
    if family:
        font.setFamily(family)
    font.setPointSizeF(max(font.pointSizeF(), 10.0))
    app.setFont(font)
