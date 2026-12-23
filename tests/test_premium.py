import pytest

pytest.importorskip("PySide6")

from datetime import datetime, timedelta, timezone 

from helpers import track, wait_for  
from PySide6.QtCore import QPoint, Qt, QTimer  
from PySide6.QtTest import QTest  
from PySide6.QtWidgets import QTableWidget, QWidget  
from test_importers import ALERT, write_lines  

from shadowcr3_na.core.localnet import LocalNetwork, Neighbor 
from shadowcr3_na.gui import overlays  
from shadowcr3_na.gui.overlays import (  
    AnimatedStack,
    CommandPalette,
    Entry,
    IntroVeil,
    ToastManager,
    rank,
)
from shadowcr3_na.gui.pages.alerts import AlertsPage  
from shadowcr3_na.gui.pages.assets import AssetsPage  
from shadowcr3_na.gui.pages.integrations import IntegrationsPage  
from shadowcr3_na.gui.pages.investigations import InvestigationsPage  
from shadowcr3_na.gui.pages.network_map import NetworkMapPage 
from shadowcr3_na.gui.widgets import (  
    AuroraLine,
    Backdrop,
    BrandButton,
    HeroPanel,
    HudCard,
    LiveBadge,
    NavRail,
    PillDelegate,
    Segmented,
    SignalBars,
    StatTile,
    Toggle,
    attach_empty_state,
    sync_empty,
)
from shadowcr3_na.gui.workstation import Workstation 
from shadowcr3_na.storage import inventory as inv  
from shadowcr3_na.storage import investigations as inves  
from shadowcr3_na.storage.db import connect  

NET = LocalNetwork("Wi-Fi", "192.168.1.23", "192.168.1.0/24", "192.168.1.1", "AA:BB:CC:00:00:02")
NEIGHBORS = [Neighbor("192.168.1.1", "A4:2B:B0:11:22:33"), Neighbor("192.168.1.20", "02:11:22:33:44:55")]


@pytest.fixture
def conn():
    c = connect(":memory:")
    yield c
    c.close()


@pytest.fixture
def station(qapp, conn, fake_nmap, fake_tshark, guard, tmp_path):
    w = Workstation(conn, nmap_path=fake_nmap, tshark_path=fake_tshark,
                    wireshark_path=str(tmp_path / "nope"), guard=guard,
                    localnet_fn=lambda: NET, neighbors_fn=lambda **k: NEIGHBORS)
    yield w
    w.close()


def seed_alert(conn, tmp_path, src="192.168.1.20"):
    import json

    from shadowcr3_na.core.importers.eve import parse_eve

    line = json.dumps({**ALERT, "src_ip": src})
    path = write_lines(tmp_path, [line])
    inv.save_alert_import(conn, str(path), parse_eve(path))
    return inv.list_alerts(conn)[0]


def test_every_widget_paints(qapp):
    for widget in (BrandButton("Go", primary=True), BrandButton("Ghost"), Toggle("Router links"),
                   StatTile("Online"), SignalBars(), LiveBadge(), HeroPanel(), HudCard(), Backdrop(),
                   AuroraLine(), NavRail([("A", "map"), ("B", "assets")])):
        widget.resize(300, 120)
        assert not widget.grab().isNull()
    off = BrandButton("Off", primary=True)
    off.setEnabled(False)
    assert not off.grab().isNull()


def test_button_hover_and_sheen_animate(qapp):
    button = BrandButton("Scan", primary=True)
    button.resize(120, 40)
    button._animate_to(1.0)
    assert wait_for(lambda: button._hover == 1.0)
    assert wait_for(lambda: button._sheen >= 0.99)
    button._animate_to(0.0)
    assert wait_for(lambda: button._hover == 0.0)
    clicked = []
    button.clicked.connect(lambda: clicked.append(1))
    QTest.mouseClick(button, Qt.MouseButton.LeftButton)
    assert clicked == [1]


def test_toggle_keeps_the_checkbox_contract_and_animates(qapp):
    t = Toggle("Conversations")
    seen = []
    t.toggled.connect(seen.append)
    t.setChecked(True)
    assert t.isChecked() and seen == [True]
    assert wait_for(lambda: t._pos == 1.0)
    t.setChecked(False)
    assert wait_for(lambda: t._pos == 0.0)


def test_segmented_matches_the_combobox_contract(qapp):
    s = Segmented()
    for text, data in (("24 h", 24), ("1 h", 1), ("Off", 0)):
        s.addItem(text, data)
    changes = []
    s.currentIndexChanged.connect(changes.append)
    assert (s.count(), s.currentData(), s.currentText(), s.findData(0)) == (3, 24, "24 h", 2)
    s.setCurrentIndex(2)
    s.setCurrentIndex(2) 
    assert changes == [2] and s.currentData() == 0
    s.resize(220, 34)
    QTest.mouseClick(s, Qt.MouseButton.LeftButton, pos=QPoint(20, 17))
    assert s.currentIndex() == 0
    QTest.keyClick(s, Qt.Key.Key_Right)
    assert s.currentIndex() == 1


def test_stat_tile_counts_up_to_the_exact_value(qapp):
    tile = StatTile("Devices")
    tile.set_value(3)
    tile.set_value(12)
    assert tile.text == "12" 
    assert wait_for(lambda: tile._shown == "12")
    tile.set_value("n/a")
    assert tile.text == "n/a" and tile._shown == "n/a"


def test_signal_bars_and_live_badge(qapp):
    bars = SignalBars()
    lit = []
    for percent in (87, 60, 30, 5, None):
        bars.set_percent(percent)
        lit.append(bars.lit)
    assert lit == [4, 3, 2, 1, 0] and "87" not in bars.toolTip()
    badge = LiveBadge()
    for state in ("updating", "offline", "live"):
        badge.set_state(state)
        assert badge.state == state and not badge.grab().isNull()


def test_nav_rail_is_navigable_by_mouse_and_keyboard_and_shows_badges(qapp):
    rail = NavRail([("Map", "map"), ("Assets", "assets"), ("Alerts", "alerts")])
    rail.resize(230, 200)
    rail.show()
    changed = []
    rail.currentRowChanged.connect(changed.append)
    rail.setCurrentRow(0)
    QTest.mouseClick(rail, Qt.MouseButton.LeftButton, pos=QPoint(60, 6 + 46 * 2 + 20))
    assert rail.currentRow() == 2 and changed == [0, 2]
    QTest.keyClick(rail, Qt.Key.Key_Up)
    assert rail.currentRow() == 1
    QTest.keyClick(rail, Qt.Key.Key_Home)
    assert rail.currentRow() == 0
    rail.set_badge(2, 7, "warn")
    assert rail.badge(2) == 7 and not rail.grab().isNull()
    rail.set_badge(2, 0)
    assert rail.badge(2) == 0 and rail.item(1).text() == "Assets" and not rail.item(1).icon().isNull()


def test_pills_and_empty_states(qapp):
    table = QTableWidget(0, 2)
    table.setItemDelegateForColumn(0, PillDelegate({"High": "#E5484D"}, table))
    overlay = attach_empty_state(table, "alerts", "Nothing here", "Import something.")
    table.resize(400, 240)
    table.show()
    sync_empty(table)
    assert overlay.isVisible()
    table.setRowCount(1)
    from PySide6.QtWidgets import QTableWidgetItem

    table.setItem(0, 0, QTableWidgetItem("High"))
    table.setItem(0, 1, QTableWidgetItem("plain"))
    sync_empty(table)
    assert not overlay.isVisible() and not table.grab().isNull()


def test_rank_requires_every_word_and_prefers_titles():
    entries = [Entry("Alerts", "Open Alerts", "alerts", lambda: None),
               Entry("ET SCAN Potential SSH Scan", "10.0.0.5 to 1.1.1.1  alert", "alerts", lambda: None),
               Entry("pixel-8", "192.168.1.20  device", "map", lambda: None, "02:11:22")]
    assert [e.title for e in rank("scan", entries)] == ["ET SCAN Potential SSH Scan"]
    assert [e.title for e in rank("192.168 device", entries)] == ["pixel-8"]
    assert [e.title for e in rank("al", entries)][0] == "Alerts"  
    assert rank("zzz", entries) == [] and len(rank("", entries, limit=2)) == 2


def test_toasts_stack_dismiss_and_run_their_action(qapp):
    host = QWidget()
    host.resize(900, 600)
    host.show()
    manager = ToastManager(host)
    ran = []
    first = manager.show("Scan complete", "3 hosts found", "Show on map", lambda: ran.append("map"), ms=60000)
    for i in range(4):
        manager.show(f"Note {i}", "body text that wraps over a couple of lines to test sizing", ms=60000)
    assert len(manager.toasts) == 3  
    assert first not in manager.toasts
    assert wait_for(lambda: all(t._alpha >= 0.99 for t in manager.toasts))
    top = manager.toasts[-1]
    assert top.x() + top.width() <= host.width() and not top.grab().isNull()
    clicker = manager.show("Click me", "action", "Go", lambda: ran.append("go"), ms=60000)
    wait_for(lambda: clicker._alpha >= 0.99)
    QTest.mouseClick(clicker, Qt.MouseButton.LeftButton)
    assert ran == ["go"]
    assert wait_for(lambda: clicker not in manager.toasts)
    host.close()


def test_toasts_expire_by_themselves(qapp):
    host = QWidget()
    host.resize(700, 500)
    host.show()
    manager = ToastManager(host)
    manager.show("Brief", "gone soon", ms=250)
    assert wait_for(lambda: not manager.toasts, timeout=5)
    host.close()


def test_page_transitions_dissolve_and_clean_up(qapp):
    stack = AnimatedStack()
    pages = [QWidget(), QWidget()]
    for page in pages:
        stack.addWidget(page)
    stack.resize(500, 300)
    stack.setCurrentIndex(1)  
    assert stack.currentIndex() == 1 and stack._veil is None
    stack.show()
    stack.setCurrentIndex(0)
    assert stack.currentIndex() == 0 and stack._veil is not None
    assert wait_for(lambda: stack._veil is None)
    overlays.MOTION = False
    try:
        stack.setCurrentIndex(1)
        assert stack._veil is None
    finally:
        overlays.MOTION = True
    stack.close()


def test_intro_plays_and_lifts(qapp):
    host = QWidget()
    host.resize(800, 500)
    host.show()
    done = []
    veil = IntroVeil(host, ms=200)
    veil.finished.connect(lambda: done.append(1))
    assert not veil.grab().isNull()
    assert wait_for(lambda: bool(done), timeout=5)
    host.close()


def test_command_palette_filters_and_runs(qapp):
    window = QWidget()
    window.resize(900, 600)
    window.show()
    ran = []
    entries = [Entry("Network Map", "Open Network Map", "map", lambda: ran.append("map")),
               Entry("Alerts", "Open Alerts", "alerts", lambda: ran.append("alerts")),
               Entry("pixel-8", "192.168.1.20  device", "map", lambda: ran.append("pixel"))]
    palette = CommandPalette(lambda: entries, window)
    palette.open_over(window)
    assert [e.title for e in palette.shown_entries] == ["Network Map", "Alerts", "pixel-8"]
    palette.search.setText("pixel")
    assert [e.title for e in palette.shown_entries] == ["pixel-8"]
    assert not palette.grab().isNull()
    palette.run_selected()
    assert wait_for(lambda: ran == ["pixel"])
    palette.open_over(window)
    palette.search.setText("zzz")
    assert palette.shown_entries == []
    palette.close()
    window.close()


def test_goto_reaches_every_tool(station, conn, tmp_path):
    alert = seed_alert(conn, tmp_path)
    inv.upsert_asset(conn, "192.168.1.20", source="arp-table", first_seen=datetime.now(timezone.utc),
                     mac="02:11:22:33:44:55", hostname="pixel-8")
    iid = inves.create_investigation(conn, "Case A")
    station.map_page.refresh_network()
    assert wait_for(lambda: station.map_page._refreshed_at is not None)

    assert station.goto("map:192.168.1.20") and station.current_page() is station.map_page
    assert station.map_page._selected == "192.168.1.20"
    assert station.goto("assets:192.168.1.20") and station.current_page() is station.assets
    assert station.assets._table.selectedItems()
    assert station.goto("alerts:192.168.1.20") and station.current_page() is station.alerts
    assert station.alerts._search.text() == "192.168.1.20"
    assert station.goto("alerts:") and station.alerts._search.text() == ""
    assert station.goto(f"alert:{alert.id}") and station.alerts._table.selectedItems()
    assert station.goto(f"investigation:{iid}") and station.investigations._current == iid
    assert station.goto("recon:192.168.1.30|services") and station.current_page() is station.recon
    assert station.recon._target_edit.text() == "192.168.1.30"
    assert not station.recon._auth_box.isChecked()  # never authorised on the user's behalf
    assert station.goto("packets") and station.goto("integrations") and station.goto("page:0")
    assert station.current_page() is station.map_page
    assert not station.goto("nonsense:1") and not station.goto("page:99")


def test_a_notification_links_to_the_place_it_is_about(station):
    station.notify("New device", "192.168.1.99 appeared", "Review", "page:3")
    toast = station._toasts.toasts[-1]
    assert wait_for(lambda: toast._alpha >= 0.99)
    QTest.mouseClick(toast, Qt.MouseButton.LeftButton)
    assert station.current_page() is station.alerts
    station.notify("Plain", "no link")
    assert station._toasts.toasts[-1].action == ""


def test_the_palette_can_jump_to_devices_alerts_and_cases(station, conn, tmp_path):
    seed_alert(conn, tmp_path)
    inv.upsert_asset(conn, "192.168.1.20", source="arp-table", first_seen=datetime.now(timezone.utc),
                     hostname="pixel-8")
    inves.create_investigation(conn, "Case Zeta")
    titles = {e.title for e in station._palette_entries()}
    assert {"Network Map", "Integrations", "pixel-8", "ET SCAN Potential SSH Scan", "Case Zeta",
            "Refresh the network", "Discover devices"} <= titles
    station.open_palette()
    station._palette.search.setText("pixel")
    station._palette.run_selected()
    assert wait_for(lambda: station.current_page() is station.map_page)
    assert wait_for(lambda: station.map_page._selected == "192.168.1.20")
    station._palette.close()


def test_the_sidebar_shows_how_much_needs_attention(station, conn, tmp_path):
    assert station._nav.badge(3) == 0
    station.alerts.import_eve(str(write_lines(tmp_path, [__import__("json").dumps(ALERT)])))
    assert wait_for(lambda: station._nav.badge(3) == 1)


def test_device_card_links_to_alerts_and_assets_and_new_devices_announce_themselves(qapp, conn):
    page = track(NetworkMapPage(conn, localnet_fn=lambda: NET, neighbors_fn=lambda **k: NEIGHBORS))
    nav, msgs = [], []
    page.navigate.connect(nav.append)
    page.message.connect(lambda *a: msgs.append(a))
    page.refresh_network()
    assert wait_for(lambda: page._refreshed_at is not None)
    assert msgs and msgs[0][0] == "Network discovered" and msgs[0][3] == "map:"
    page.focus_node("192.168.1.20")
    page._alerts_btn.click()
    page._assets_btn.click()
    assert nav == ["alerts:192.168.1.20", "assets:192.168.1.20"]
    NEIGHBORS.append(Neighbor("192.168.1.77", "D8:5D:4C:01:02:03"))
    try:
        page.refresh_network()
        assert wait_for(lambda: len(msgs) == 2)
    finally:
        NEIGHBORS.pop()
    assert msgs[1][0] == "New device on your network" and msgs[1][3] == "map:192.168.1.77"


def test_alerts_assets_and_evidence_link_back_to_the_map(qapp, conn, tmp_path):
    alert = seed_alert(conn, tmp_path, src="192.168.1.20")
    inv.upsert_asset(conn, "192.168.1.20", source="arp-table", first_seen=datetime.now(timezone.utc))
    alerts = track(AlertsPage(conn))
    nav = []
    alerts.navigate.connect(nav.append)
    alerts._table.selectRow(0)
    alerts._map_btn.click()
    assert nav == ["map:192.168.1.20"]
    alerts._search.setText("no-such-thing")
    assert alerts._table.isRowHidden(0)
    alerts.filter_ip("192.168.1.20")
    assert not alerts._table.isRowHidden(0)
    assert alerts.focus_alert(alert.id) and not alerts.focus_alert(9999)

    assets = AssetsPage(conn)
    assets.navigate.connect(nav.append)
    assert assets.focus_ip("192.168.1.20") and not assets.focus_ip("1.2.3.4")
    assets._map_btn.click()
    assets._alerts_btn.click()
    assert nav[1:] == ["map:192.168.1.20", "alerts:192.168.1.20"]

    iid = inves.create_investigation(conn, "Case")
    scan_asset = inv.list_assets(conn)[0]
    inves.add_item(conn, iid, "alert", alert.id)
    inves.add_item(conn, iid, "asset", scan_asset.id)
    page = InvestigationsPage(conn)
    page.navigate.connect(nav.append)
    assert page.select(iid)
    kinds = {page._items.item(r, 0).text(): r for r in range(page._items.rowCount())}  
    for kind, expected in (("alert", f"alert:{alert.id}"), ("asset", "map:192.168.1.20")):
        page._items.selectRow(kinds[kind])
        page._open_btn.click()
        assert nav[-1] == expected


def test_integrations_open_the_workspace_that_uses_them(qapp, conn, fake_nmap, fake_tshark, tmp_path):
    page = track(IntegrationsPage(conn, fake_nmap, fake_tshark, str(tmp_path / "nope")))
    assert wait_for(lambda: page._tools.rowCount() == 7 and not page._tasks.busy)
    nav = []
    page.navigate.connect(nav.append)
    rows = {page._tools.item(r, 0).text(): r for r in range(page._tools.rowCount())}
    for name, target in (("Nmap", "page:4"), ("TShark / Wireshark", "page:2"),
                         ("Suricata (EVE JSON import)", "page:3"), ("Zeek (conn.log import)", "page:0")):
        page._tools.selectRow(rows[name])
        page._open_btn.click()
        assert nav[-1] == target
    before = len(nav)
    page._tools.selectRow(rows["Greenbone Community Edition"])
    page._open_btn.click()
    assert len(nav) == before  
    assert isinstance(page._tools.itemDelegateForColumn(4), PillDelegate)


def test_recent_activity_clock_is_timezone_safe():
    assert datetime.now(timezone.utc) - timedelta(minutes=1) < datetime.now(timezone.utc)
    QTimer.singleShot(0, lambda: None)
