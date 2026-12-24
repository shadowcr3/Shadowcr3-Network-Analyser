import re
from pathlib import Path

import pytest

pytest.importorskip("PySide6")

from helpers import wait_for 
from PySide6.QtGui import QColor  

from shadowcr3_na import branding as b  
from shadowcr3_na.gui import theme  
from shadowcr3_na.gui.pages import map_view 
from shadowcr3_na.gui.widgets import BrandButton  

SRC = Path(__file__).resolve().parent.parent / "src" / "shadowcr3_na"
SPEC = {  # token -> hex from the specification
    "BG": "#111110", "SIDEBAR": "#151513", "HEADER": "#191917", "CARD": "#1B1B19", "RAISED": "#272724",
    "ELEVATED": "#302E2A", "INPUT": "#171715", "TOOLTIP": "#302E2A", "LINE": "#3B3734",
    "LINE_SUBTLE": "#302D29", "LINE_STRONG": "#514B45", "DIVIDER": "#302D29", "FOCUS": "#C98276",
    "ACCENT": "#B65D50", "ACCENT_HOVER": "#C98276", "ACCENT_PRESSED": "#984A40", "ACCENT_MUTED": "#75443D",
    "NAV_SELECTED": "#38201E", "ACCENT_TEXT": "#E8B0A6", "TEXT": "#EAE6E3", "TEXT_2": "#B0AAA4",
    "MUTED": "#85817C", "DISABLED": "#625E59", "INVERSE": "#111110", "CRITICAL": "#D65B57",
    "WARNING": "#D6A052", "INFO": "#7D9BA5", "SUCCESS": "#78A886", "MAP_BG": "#10110F", "NODE": "#9A938B",
    "NODE_SELECTED": "#C98276", "NODE_SERVER": "#B65D50", "NODE_ROUTER": "#A99A85", "LINK": "#55514B",
    "LINK_ACTIVE": "#C98276", "NODE_SUSPECT": "#D6A052", "CHART_BG": "#1B1B19", "CHART_PLOT": "#171715",
    "CHART_GRID": "#302D29", "CHART_AXIS": "#B0AAA4", "CHART_AXIS_TITLE": "#EAE6E3",
    "NOTIFY_BG": "#272724", "NOTIFY_BORDER": "#3B3734", "UNREAD": "#B65D50",
}


def luminance(hex_: str) -> float:
    r, g, bl = (int(hex_[i:i + 2], 16) / 255 for i in (1, 3, 5))
    f = lambda v: v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(bl)


def contrast(a: str, c: str) -> float:
    hi, lo = sorted((luminance(a), luminance(c)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def test_tokens_match_the_specification_exactly():
    for name, hex_ in SPEC.items():
        assert getattr(b, name).upper() == hex_.upper(), name
    assert b.SERIES == ("#B65D50", "#7D9BA5", "#A99A85", "#78A886", "#85817C", "#D6A052")


def test_the_theme_dictionaries_come_from_the_tokens():
    d = theme.DARK
    assert (d["bg"], d["surface"], d["surface2"], d["input"], d["border"]) == (
        b.BG, b.CARD, b.RAISED, b.INPUT, b.LINE)
    assert (d["accent"], d["sel"], d["focus"]) == (b.ACCENT, b.NAV_SELECTED, b.FOCUS)
    assert set(theme.LIGHT) == set(theme.DARK)
    assert all(re.fullmatch(r"#[0-9A-Fa-f]{6}", v) for v in {**theme.DARK, **theme.LIGHT}.values())


def test_text_is_readable_on_every_surface():
    for surface in (b.BG, b.CARD, b.RAISED, b.ELEVATED, b.INPUT, b.SIDEBAR, b.HEADER):
        assert contrast(b.TEXT, surface) >= 7.0, surface
        assert contrast(b.TEXT_2, surface) >= 5.5, surface
    assert contrast(b.TEXT, b.NAV_SELECTED) >= 7.0 and contrast(b.ACCENT_TEXT, b.NAV_SELECTED) >= 7.0
    for status in (b.CRITICAL, b.WARNING, b.INFO, b.SUCCESS):
        assert contrast(status, b.CARD) >= 4.5, status
    assert contrast(b.MUTED, b.CARD) >= 4.4       
    assert contrast(b.ACCENT, b.CARD) >= 3.0       
    for dark_text in (theme.LIGHT["text"], theme.LIGHT["text2"], theme.LIGHT["accent_text"]):
        assert contrast(dark_text, theme.LIGHT["surface"]) >= 6.0
    assert contrast(b.INK, b.WHITE) >= 12 and contrast(b.ACCENT_DARK, b.WHITE) >= 6


def test_no_gradients_glows_or_old_palette_anywhere():
    banned = ("Gradient(", "19C3B1", "25, 195, 177", "8B7CFF", "E8C77A", "aurora")
    for path in SRC.rglob("*.py"):
        text = path.read_text()
        for needle in banned:
            assert needle not in text, f"{path.name} still contains {needle}"


def test_colours_are_centralised():
    for path in SRC.rglob("*.py"):
        if path.name in ("branding.py", "theme.py"):
            continue
        assert not re.search(r"#[0-9A-Fa-f]{6}\b", path.read_text()), path.name


def test_map_nodes_are_neutral_and_red_marks_only_selection_and_activity():
    assert map_view.COLORS["device"] == b.NODE and map_view.COLORS["gateway"] == b.NODE_ROUTER
    assert b.ACCENT not in map_view.COLORS.values() and b.NODE_SELECTED not in map_view.COLORS.values()
    assert b.NODE_SUSPECT == b.WARNING


def test_button_variants_and_states_follow_the_spec(qapp):
    c = theme.DARK
    primary, secondary = BrandButton("Scan", primary=True), BrandButton("Cancel")
    delete = BrandButton("Delete investigation")
    assert delete.property("destructive") and not primary.property("destructive")
    fill, border, text = primary._colors()
    assert (fill.name().upper(), border.name().upper(), text.name().upper()) == (
        b.CARD, b.ACCENT, b.TEXT)  
    fill, border, text = secondary._colors()
    assert (fill.name().upper(), border.name().upper()) == (b.RAISED, b.LINE)
    fill, border, text = delete._colors()
    assert (text.name().upper(), border.name().upper()) == (b.CRITICAL, b.ACCENT_MUTED)
    primary._animate_to(1.0)
    assert wait_for(lambda: primary._hover == 1.0)
    fill, border, _ = primary._colors()
    assert (fill.name().upper(), border.name().upper()) == (b.RAISED, b.ACCENT_HOVER)
    primary.setEnabled(False)
    assert primary._colors()[2].name().upper() == b.DISABLED and c["disabled"] == b.DISABLED


def test_theme_switching_keeps_working(qapp):
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    for name in ("light", "dark", "system", "dark"):
        theme.apply_theme(app, name)
        assert theme.current()["accent"] == b.ACCENT
        sheet = app.styleSheet()
        assert b.ACCENT in sheet and "QHeaderView::section" in sheet
    assert theme.current() is theme.DARK
    theme.apply_theme(app, "light")
    assert theme.current()["bg"] == theme.LIGHT["bg"] and QColor(theme.current()["surface"]).lightness() > 200
    theme.apply_theme(app, "dark")


def test_red_stays_within_the_ten_percent_budget(qapp, tmp_path):
    from datetime import datetime, timezone

    from shadowcr3_na.demo import DemoFeed, seed_demo
    from shadowcr3_na.gui.workstation import Workstation
    from shadowcr3_na.storage.db import connect

    conn = connect(":memory:")
    seed_demo(conn)
    feed = DemoFeed()
    w = Workstation(conn, localnet_fn=feed.localnet, neighbors_fn=feed.neighbors, demo=True)
    w.resize(1360, 840)
    w.show()
    try:
        assert wait_for(lambda: w.map_page._refreshed_at is not None)
        import time

        end = time.monotonic() + 1.5  
        while time.monotonic() < end:
            qapp.processEvents()
        w.map_page.focus_node("192.168.1.36")
        image = w.grab().toImage()
        red = total = 0
        for y in range(0, image.height(), 2):
            for x in range(0, image.width(), 2):
                px = image.pixelColor(x, y)
                total += 1
                if px.red() > px.green() + 28 and px.red() > px.blue() + 28 and px.red() > 80:
                    red += 1
        share = red / total
        assert 0.0005 < share < 0.10, f"red share {share:.2%}"
        assert datetime.now(timezone.utc)
    finally:
        w.close()
        conn.close()


def test_header_band_stays_graphite_and_readable_in_the_light_theme(qapp, conn_factory=None):
    from PySide6.QtWidgets import QApplication

    from shadowcr3_na.gui.pages.network_map import NetworkMapPage
    from shadowcr3_na.storage.db import connect

    app = QApplication.instance()
    theme.apply_theme(app, "light")
    conn = connect(":memory:")
    page = NetworkMapPage(conn, localnet_fn=lambda: None, neighbors_fn=lambda **k: [])
    try:
        assert b.TEXT in page._title.styleSheet() and b.TEXT_2 in page._subtitle.styleSheet()
        fill, border, text = page._refresh_btn._colors()
        assert (fill.name().upper(), text.name().upper()) == (b.CARD, b.TEXT)  
        assert contrast(b.TEXT, b.HEADER) >= 7
    finally:
        page.shutdown()
        conn.close()
        theme.apply_theme(app, "dark")
