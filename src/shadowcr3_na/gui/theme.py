"""Brand theme: Fusion + palette + one stylesheet. Light, dark and system follow the same identity."""
from __future__ import annotations

from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

from shadowcr3_na import branding as b

THEMES = ("system", "light", "dark")

DARK = dict(bg="#0F1626", surface="#151F35", surface2="#1B2744", text="#E6EAF2", muted="#93A1BC",
            border="#26345A", input="#0F1830", sel="rgba(25,195,177,0.28)")
LIGHT = dict(bg="#F3F6FB", surface="#FFFFFF", surface2="#EDF1F8", text="#111827", muted="#5B6B85",
             border="#D5DCE8", input="#FFFFFF", sel="rgba(25,195,177,0.22)")


def stylesheet(c: dict[str, str]) -> str:
    return f"""
QFrame#sidebar {{ background: {b.NAVY}; }}
QListWidget#nav {{ background: transparent; border: none; outline: none; }}
QListWidget#nav::item {{ padding: 11px 12px; margin: 2px 12px; border-radius: 11px;
    color: {b.BAND_TEXT}; border-left: 3px solid transparent; }}
QListWidget#nav::item:hover {{ background: {b.NAVY_3}; color: #FFFFFF; }}
QListWidget#nav::item:selected {{ background: rgba(25,195,177,0.16); color: {b.ACCENT};
    border-left: 3px solid {b.ACCENT}; }}
QLabel#sidebarNote {{ color: {b.MUTED}; font-size: 8pt; padding: 0 18px 14px 18px; }}
QFrame#card {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 14px; }}
QFrame#hero {{ border-radius: 16px; border: 1px solid #26345A;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {b.NAVY}, stop:1 {b.NAVY_3}); }}
QLabel#h1 {{ font-size: 21pt; font-weight: 700; color: #FFFFFF; }}
QLabel#h2 {{ font-size: 13pt; font-weight: 700; color: {c['text']}; }}
QLabel#sub {{ color: {b.BAND_TEXT}; }}
QLabel#muted {{ color: {c['muted']}; }}
QLabel#kv {{ color: {c['muted']}; font-size: 8pt; }}
QLabel#badge {{ border-radius: 9px; padding: 2px 10px; font-weight: 700; font-size: 8pt;
    background: {c['surface2']}; color: {c['text']}; }}
QFrame#chip {{ background: rgba(255,255,255,0.06); border: 1px solid rgba(255,255,255,0.10);
    border-radius: 13px; }}
QLabel#chipValue {{ font-size: 19pt; font-weight: 700; color: #FFFFFF; }}
QLabel#chipLabel {{ color: {b.BAND_TEXT}; font-size: 8pt; }}
QPushButton {{ background: {c['surface2']}; color: {c['text']}; border: 1px solid {c['border']};
    border-radius: 9px; padding: 7px 14px; }}
QPushButton:hover {{ border-color: {b.ACCENT}; }}
QPushButton:pressed {{ background: {c['border']}; }}
QPushButton:disabled {{ color: {c['muted']}; background: {c['surface']}; }}
QPushButton[primary="true"] {{ background: {b.ACCENT}; color: {b.NAVY}; border: none;
    font-weight: 700; }}
QPushButton[primary="true"]:hover {{ background: #3FE0CF; }}
QPushButton[primary="true"]:disabled {{ background: {c['border']}; color: {c['muted']}; }}
QLineEdit, QComboBox, QSpinBox, QPlainTextEdit {{ background: {c['input']}; color: {c['text']};
    border: 1px solid {c['border']}; border-radius: 9px; padding: 6px 9px;
    selection-background-color: {b.ACCENT}; selection-color: {b.NAVY}; }}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QPlainTextEdit:focus {{ border-color: {b.ACCENT}; }}
QComboBox QAbstractItemView {{ background: {c['surface']}; color: {c['text']};
    selection-background-color: {b.ACCENT}; selection-color: {b.NAVY}; }}
QTableView, QTableWidget, QListWidget {{ background: {c['surface']};
    alternate-background-color: {c['surface2']}; color: {c['text']}; gridline-color: transparent;
    border: 1px solid {c['border']}; border-radius: 10px; selection-background-color: {c['sel']};
    selection-color: {c['text']}; }}
QHeaderView::section {{ background: {b.NAVY}; color: #FFFFFF; padding: 7px 9px; border: none;
    font-weight: 700; }}
QCheckBox {{ spacing: 8px; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border-radius: 5px; border: 1px solid {c['border']};
    background: {c['input']}; }}
QCheckBox::indicator:checked {{ background: {b.ACCENT}; border-color: {b.ACCENT}; }}
QProgressBar {{ border: none; background: {c['surface2']}; border-radius: 3px; max-height: 5px; }}
QProgressBar::chunk {{ background: {b.ACCENT}; border-radius: 3px; }}
QScrollBar:vertical {{ width: 10px; background: transparent; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {c['border']}; border-radius: 4px; min-height: 28px; }}
QScrollBar:horizontal {{ height: 10px; background: transparent; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {c['border']}; border-radius: 4px; min-width: 28px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QToolTip {{ background: {b.NAVY}; color: #FFFFFF; border: 1px solid {b.ACCENT}; padding: 6px; }}
QMenu {{ background: {c['surface']}; color: {c['text']}; border: 1px solid {c['border']}; }}
QMenu::item:selected {{ background: {b.ACCENT}; color: {b.NAVY}; }}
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
    c = DARK if dark else LIGHT
    pal = QPalette(base)
    for role, key in ((QPalette.ColorRole.Window, "bg"), (QPalette.ColorRole.Base, "surface"),
                      (QPalette.ColorRole.AlternateBase, "surface2"), (QPalette.ColorRole.Button, "surface2"),
                      (QPalette.ColorRole.WindowText, "text"), (QPalette.ColorRole.Text, "text"),
                      (QPalette.ColorRole.ButtonText, "text"), (QPalette.ColorRole.Mid, "border"),
                      (QPalette.ColorRole.ToolTipBase, "surface"), (QPalette.ColorRole.ToolTipText, "text")):
        pal.setColor(role, QColor(c[key]))
    pal.setColor(QPalette.ColorRole.Highlight, QColor(b.ACCENT))
    pal.setColor(QPalette.ColorRole.HighlightedText, QColor(b.NAVY))
    app.setPalette(pal)
    app.setStyleSheet(stylesheet(c))
    font = app.font()
    font.setPointSizeF(max(font.pointSizeF(), 10.0))
    app.setFont(font)
