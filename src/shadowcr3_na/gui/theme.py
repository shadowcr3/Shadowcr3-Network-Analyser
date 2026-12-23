from __future__ import annotations

from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import QApplication

from shadowcr3_na import branding as b

THEMES = ("system", "light", "dark")

DARK = dict(
    bg="#111110", sidebar="#151513", header="#191917", surface="#1B1B19", surface2="#272724",
    raised="#272724", border="#3B3734", text="#EAE6E3", secondary="#B0AAA4", muted="#85817C",
    accent="#B65D50", accent_hover="#C98276", selected_nav="#38201E", input="#191917",
    input_focus="#B65D50", table_header="#22221F", table_alt="#191917",
    sel="rgba(182,93,80,0.32)",
    nav="#151513", nav2="#191917", nav3="#272724", band="#B0AAA4",
    critical="#D65B57", warning="#D6A052", information="#7D9BA5", success="#78A886",
)
LIGHT = dict(bg="#F3F6FB", surface="#FFFFFF", surface2="#EDF1F8", text="#111827", muted="#5B6B85",
             border="#D5DCE8", input="#FFFFFF", sel="rgba(25,195,177,0.22)",
             sidebar=b.NAVY, header=b.NAVY, raised=b.NAVY_3, secondary="#5B6B85",
             accent=b.ACCENT, accent_hover="#3FE0CF", selected_nav="rgba(25,195,177,0.28)",
             input_focus=b.ACCENT, table_header=b.NAVY, table_alt="#EDF1F8",
             nav=b.NAVY, nav2=b.NAVY_2, nav3=b.NAVY_3, band=b.BAND_TEXT,
             critical="#D65B57", warning="#D6A052", information="#7D9BA5", success="#78A886")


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
    dark = c is DARK
    return f"""
QFrame#sidebar {{ background: {c['sidebar']}; }}
QLabel#sidebarNote {{ color: {c['muted']}; font-size: 8pt; padding: 0 18px 14px 18px; }}
QLabel#h1 {{ font-size: 21pt; font-weight: 700; color: #FFFFFF; }}
QLabel#h2 {{ font-size: 13pt; font-weight: 700; color: {c['text']}; }}
QLabel#sub {{ color: {c['secondary']}; }}
QLabel#muted {{ color: {c['muted']}; }}
QLabel#kv {{ color: {c['muted']}; font-size: 8pt; }}
QLabel#badge {{ border-radius: 9px; padding: 2px 10px; font-weight: 700; font-size: 8pt;
    background: {c['surface2']}; color: {c['text']}; }}
QPushButton {{ background: {c['surface'] if dark else c['surface2']}; color: {c['text']}; border: 1px solid {c['border']};
    border-radius: 9px; padding: 7px 14px; }}
QPushButton:hover {{ border-color: {c['accent_hover']}; }}
QPushButton:pressed {{ background: {c['border']}; }}
QPushButton:disabled {{ color: {c['muted']}; background: {c['surface']}; }}
QPushButton[primary="true"] {{ background: {c['surface'] if dark else c['accent']}; color: {c['text'] if dark else c['nav']}; border: {'1px solid ' + c['accent'] if dark else 'none'};
    font-weight: 700; }}
QPushButton[primary="true"]:hover {{ background: {c['surface2'] if dark else c['accent_hover']}; border-color: {c['accent_hover']}; color: {c['text']}; }}
QPushButton[primary="true"]:disabled {{ background: {c['border']}; color: {c['muted']}; }}
QLineEdit, QComboBox, QSpinBox, QPlainTextEdit {{ background: {c['input']}; color: {c['text']};
    border: 1px solid {c['border']}; border-radius: 9px; padding: 6px 9px;
    selection-background-color: {c['accent']}; selection-color: {c['nav']}; }}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QPlainTextEdit:focus {{ border-color: {c['input_focus']}; }}
QComboBox QAbstractItemView {{ background: {c['surface']}; color: {c['text']};
    selection-background-color: {c['accent']}; selection-color: {c['nav']}; }}
QTableView, QTableWidget, QListWidget {{ background: {c['surface']};
    alternate-background-color: {c['table_alt']}; color: {c['text']}; gridline-color: transparent;
    border: 1px solid {c['border']}; border-radius: 10px; selection-background-color: {c['sel']};
    selection-color: {c['text']}; }}
QHeaderView::section {{ background: {c['table_header']}; color: #FFFFFF; padding: 7px 9px; border: none;
    font-weight: 700; }}
QCheckBox {{ spacing: 8px; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border-radius: 5px; border: 1px solid {c['border']};
    background: {c['input']}; }}
QCheckBox::indicator:checked {{ background: {c['accent']}; border-color: {c['accent']}; }}
QProgressBar {{ border: none; background: {c['surface2']}; border-radius: 3px; max-height: 5px; }}
QProgressBar::chunk {{ background: {c['accent']}; border-radius: 3px; }}
QScrollBar:vertical {{ width: 10px; background: transparent; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {c['border']}; border-radius: 4px; min-height: 28px; }}
QScrollBar:horizontal {{ height: 10px; background: transparent; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {c['border']}; border-radius: 4px; min-width: 28px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QToolTip {{ background: {c['nav']}; color: #FFFFFF; border: 1px solid {c['accent']}; padding: 6px; }}
QMenu {{ background: {c['surface']}; color: {c['text']}; border: 1px solid {c['border']}; }}
QMenu::item:selected {{ background: {c['accent']}; color: {c['nav']}; }}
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
    pal.setColor(QPalette.ColorRole.Highlight, QColor(c["accent"]))
    pal.setColor(QPalette.ColorRole.HighlightedText, QColor(c["nav"]))
    app.setPalette(pal)
    app.setStyleSheet(stylesheet(c))
    font = app.font()
    family = _first_available(UI_FONTS)
    if family:
        font.setFamily(family)
    font.setPointSizeF(max(font.pointSizeF(), 10.0))
    app.setFont(font)
