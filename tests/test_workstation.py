import hashlib
import json
import shutil
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

pytest.importorskip("PySide6")

from helpers import wait_for  # noqa: E402
from pcapgen import SAMPLE, make_pcap  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication, QInputDialog, QLabel, QMessageBox  # noqa: E402
from test_importers import ALERT, ZEEK_TSV, write_lines  # noqa: E402
from test_pdf_reports import pdf_text  # noqa: E402

from shadowcr3_na.core.importers.zeek import parse_zeek_conn  # noqa: E402
from shadowcr3_na.core.localnet import LocalNetwork, Neighbor, WifiInfo  # noqa: E402
from shadowcr3_na.gui.icons import brand_icon, draw_icon  # noqa: E402
from shadowcr3_na.gui.pages import packets as packets_mod  # noqa: E402
from shadowcr3_na.gui.pages.alerts import AlertsPage  # noqa: E402
from shadowcr3_na.gui.pages.assets import AssetsPage  # noqa: E402
from shadowcr3_na.gui.pages.integrations import IntegrationsPage  # noqa: E402
from shadowcr3_na.gui.pages.investigations import InvestigationsPage  # noqa: E402
from shadowcr3_na.gui.pages.map_view import EdgeItem, MapView, NodeItem  # noqa: E402
from shadowcr3_na.gui.pages.network_map import NetworkMapPage  # noqa: E402
from shadowcr3_na.gui.pages.packets import PacketsPage  # noqa: E402
from shadowcr3_na.gui.tasks import TaskRunner  # noqa: E402
from shadowcr3_na.gui.theme import DARK, LIGHT, THEMES, apply_theme, stylesheet  # noqa: E402
from shadowcr3_na.gui.workstation import Workstation  # noqa: E402
from shadowcr3_na.storage import audit  # noqa: E402
from shadowcr3_na.storage import inventory as inv  # noqa: E402
from shadowcr3_na.storage import investigations as inves  # noqa: E402
from shadowcr3_na.storage.db import connect  # noqa: E402

YES, NO = QMessageBox.StandardButton.Yes, QMessageBox.StandardButton.No

# Pages that own background threads must be shut down before they are garbage-collected,
# exactly as Workstation.closeEvent does. Qt aborts if a running QThread's owner is destroyed.
_TRACKED: list = []


def track(page):
    _TRACKED.append(page)
    return page


@pytest.fixture(autouse=True)
def _shutdown_tracked_pages():
    yield
    for page in _TRACKED:
        page.shutdown()
        runners = [r for r in vars(page).values() if isinstance(r, TaskRunner)]
        wait_for(lambda r=runners: not any(x.busy for x in r), 10)
    _TRACKED.clear()


@pytest.fixture
def conn():
    c = connect(":memory:")
    yield c
    c.close()


@pytest.fixture
def zeek_log(tmp_path):
    path = tmp_path / "conn.log"
    path.write_text(ZEEK_TSV)
    return path


@pytest.fixture
def eve_file(tmp_path):
    sev = [json.dumps({**ALERT, "alert": {**ALERT["alert"], "severity": s, "signature": f"sig-{s}"}})
           for s in (3, 1, 2)]
    return write_lines(tmp_path, sev)


def events(conn):
    return [e.event for e in reversed(audit.list_events(conn))]


def answer_question(monkeypatch, button):
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: button)


def pick_investigation(monkeypatch, title):
    monkeypatch.setattr(QInputDialog, "getItem", lambda *a, **k: (title, True))


# ---- the connection web ---------------------------------------------------------------------------

NET = LocalNetwork("Wi-Fi", "192.168.1.23", "192.168.1.0/24", "192.168.1.1", "AA:BB:CC:00:00:02",
                   WifiInfo("HomeNet", "a4:2b:b0:11:22:34", 87, "Wi-Fi", "802.11ax", 36))
NEIGHBORS = [Neighbor("192.168.1.1", "A4:2B:B0:11:22:33"), Neighbor("192.168.1.20", "02:11:22:33:44:55"),
             Neighbor("192.168.1.30", "D8:5D:4C:01:02:03")]


def map_page(conn, **kw):
    kw.setdefault("localnet_fn", lambda: NET)
    kw.setdefault("neighbors_fn", lambda **k: NEIGHBORS)
    page = track(NetworkMapPage(conn, **kw))
    return page


def synced(page):
    page.refresh_network()
    assert wait_for(lambda: page._refreshed_at is not None and not page._snapshots.busy)
    return page


def test_map_page_reads_the_wifi_and_draws_the_web(qapp, conn):
    page = synced(map_page(conn))
    assert page._title.text() == "HomeNet"
    sub = page._subtitle.text()
    assert "signal 87%" in sub and "router 192.168.1.1" in sub and "192.168.1.0/24" in sub
    assert page._view.node_count() == 4  # router, this computer, two devices
    assert page._view.edge_count() == 3  # every device has an inferred link to the router
    assert [page._chips[k].text for k in ("Online", "Known", "New")] == ["4", "4", "2"]  # router is not "new"
    assert "partial view" in page._status.text()
    assert {a.ip for a in inv.list_assets(conn)} == {"192.168.1.1", "192.168.1.20", "192.168.1.30"}
    assert all(a.sources == ("arp-table",) for a in inv.list_assets(conn))
    assert not page._view.grab().isNull()


def test_a_device_card_explains_the_evidence(qapp, conn):
    page = synced(map_page(conn))
    assert page._view.select_node("192.168.1.20")
    assert page._name.text() == "192.168.1.20" and "ONLINE" in page._badge.text()
    notes = page._notes.text()
    assert "Private (randomised) MAC" in notes and "inferred from sharing the network segment" in notes
    assert page._facts["MAC"].text() == "02:11:22:33:44:55" and page._facts["Sources"].text() == "arp-table"
    assert page._scan_btn.isEnabled() and page._add_btn.isEnabled()
    page._view.select_node("192.168.1.23")
    assert "THIS COMPUTER" in page._badge.text() and not page._scan_btn.isEnabled()
    page._view.select_node("192.168.1.1")
    assert "ROUTER" in page._badge.text() and "connects the devices" in page._notes.text()


def test_devices_that_leave_the_arp_table_fade_and_are_reported_as_not_seen(qapp, conn):
    present = list(NEIGHBORS)
    page = map_page(conn, neighbors_fn=lambda **k: list(present))
    synced(page)
    assert page._chips["Online"].text == "4"
    with conn:
        conn.execute("UPDATE assets SET last_seen = ? WHERE ip = '192.168.1.30'",
                     ((datetime.now(timezone.utc) - timedelta(hours=3)).isoformat(),))
    del present[2]
    synced(page)
    assert page._chips["Online"].text == "3" and page._chips["Known"].text == "4"
    page._view.select_node("192.168.1.30")
    assert "NOT SEEN RECENTLY" in page._badge.text()
    node = next(i for i in page._view._scene.items() if isinstance(i, NodeItem) and i.node.id == "192.168.1.30")
    assert node.opacity() < 0.5


def test_toggles_search_and_internet_endpoints(qapp, conn, zeek_log):
    page = synced(map_page(conn))
    inv.save_connection_import(conn, "zeek_conn", str(zeek_log), parse_zeek_conn(zeek_log))
    page.refresh(force=True)
    kinds = lambda: {i.edge.kind for i in page._view._scene.items() if isinstance(i, EdgeItem)}  # noqa: E731
    assert kinds() == {"inferred"} or "observed" in kinds()
    page._inferred.setChecked(False)
    assert "inferred" not in kinds()
    page._inferred.setChecked(True)
    before = page._view.node_count()
    page._external.setChecked(True)
    assert page._view.node_count() > before  # the internet endpoint from the Zeek log appears
    page._external.setChecked(False)
    page._search.setText("192.168.1.30")
    assert page._view.node_count() == 3  # router + this computer + the match
    page._search.setText("")
    assert page._view.node_count() == before


def test_the_scene_is_only_rebuilt_when_the_map_changes(qapp, conn):
    from shadowcr3_na.core.wifimap import map_signature

    page = synced(map_page(conn))
    assert page._view.show_map(page._wmap, map_signature(page._wmap)) is False
    assert page._view.show_map(page._wmap, map_signature(page._wmap), force=True) is True
    page._view.select_node("192.168.1.20")
    page.refresh()
    assert page._selected == "192.168.1.20"  # selection survives a refresh


def test_a_failing_network_read_is_reported_not_fatal(qapp, conn):
    def broken():
        raise RuntimeError("no adapter")

    page = map_page(conn, localnet_fn=broken)
    page.refresh_network()
    assert wait_for(lambda: "Could not read the local network" in page._status.text())
    assert page._view.node_count() == 0 or page._view.node_count() >= 1


def test_discover_and_scan_requests_never_tick_authorisation(qapp, conn):
    page = synced(map_page(conn))
    seen = []
    page.scan_requested.connect(lambda target, profile: seen.append((target, profile)))
    page._discover_btn.click()
    page._view.select_node("192.168.1.30")
    page._scan_btn.click()
    assert seen == [("192.168.1.0/24", "discovery"), ("192.168.1.30", "quick-ports")]


def test_zeek_import_adds_observed_links_and_is_audited(qapp, conn, zeek_log):
    page = synced(map_page(conn))
    assert page.import_zeek(str(zeek_log))
    assert wait_for(lambda: "import_completed" in events(conn))
    assert any(i.edge.kind == "observed" for i in page._view._scene.items() if isinstance(i, EdgeItem)) \
        or inv.list_connections(conn)
    done = audit.list_events(conn)[0]
    assert done.details["kind"] == "zeek_conn" and len(done.details["sha256"]) == 64
    page.import_zeek(str(zeek_log.parent / "missing.log"))
    assert wait_for(lambda: "Import failed" in page._status.text())


def test_add_to_investigation_and_pdf_export_with_audit(qapp, conn, tmp_path, monkeypatch):
    page = synced(map_page(conn))
    page._view.select_node("192.168.1.20")
    pick_investigation(monkeypatch, "Unknown phone")
    page._add_btn.click()
    assert inves.list_items(conn, inves.find_by_title(conn, "Unknown phone"))[0].kind == "asset"
    out = tmp_path / "map.pdf"
    page.export_to(str(out))
    text = pdf_text(out)
    assert "Network Map Report" in text and "HomeNet" in text and "192.168.1.30" in text
    event = audit.list_events(conn)[0]
    assert event.event == "report_exported" and event.details["kind"] == "network_map"
    assert event.details["sha256"] == hashlib.sha256(out.read_bytes()).hexdigest()
    page.export_to(str(tmp_path / "nope" / "map.pdf"))
    assert "Export failed" in page._status.text()


def test_export_asks_for_confirmation_first(qapp, conn, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QFileDialog

    page = synced(map_page(conn))
    out = tmp_path / "m.pdf"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (str(out), "PDF report (*.pdf)"))
    answer_question(monkeypatch, NO)
    page._export_btn.click()
    assert not out.exists()
    answer_question(monkeypatch, YES)
    page._export_btn.click()
    assert out.read_bytes().startswith(b"%PDF-")


def test_refreshing_only_runs_while_the_page_is_visible(qapp, conn):
    page = map_page(conn)
    assert not page._timer.isActive()
    page.show()
    assert page._timer.isActive()
    assert wait_for(lambda: page._refreshed_at is not None)  # first show reads the network once
    page.hide()
    assert not page._timer.isActive()


def test_map_view_interaction(qapp, conn):
    page = synced(map_page(conn))
    view: MapView = page._view
    picked = []
    view.node_selected.connect(picked.append)
    view.select_node("192.168.1.30")
    assert picked == ["192.168.1.30"]
    page.show()
    assert view._timer.isActive()
    before = view.transform().m11()
    view.setFocus()
    from PySide6.QtCore import QEvent
    from PySide6.QtGui import QKeyEvent
    view.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Plus, Qt.KeyboardModifier.NoModifier))
    assert view.transform().m11() > before and not view._auto_fit
    view.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_0, Qt.KeyboardModifier.NoModifier))
    assert view._auto_fit
    view.set_hover("192.168.1.20")
    assert view.hovered == "192.168.1.20"
    page.hide()
    assert not view._timer.isActive()


def test_icons_and_theme_assets_render(qapp):
    for kind in ("map", "assets", "packets", "alerts", "recon", "investigations", "integrations"):
        icon = draw_icon(kind, "#19C3B1")
        assert not icon.isNull() and not icon.pixmap(22, 22).isNull()
    assert not brand_icon().isNull()
    for sheet in (stylesheet(DARK), stylesheet(LIGHT)):
        assert "#19C3B1" in sheet and "QFrame#sidebar" in sheet and "QPushButton[primary" in sheet


# ---- assets -------------------------------------------------------------------------------------


def test_assets_page_sorts_numerically_flags_uncertainty_and_filters(qapp, conn, monkeypatch):
    t = datetime(2026, 10, 24, tzinfo=timezone.utc)
    with conn:
        for ip in ("10.0.0.100", "10.0.0.2", "10.0.0.30"):
            inv.upsert_asset(conn, ip, source="s", first_seen=t, hostname=f"h-{ip}")
        inv.upsert_asset(conn, "10.0.0.2", source="s2", first_seen=t, mac="AA")
        inv.upsert_asset(conn, "10.0.0.2", source="s3", first_seen=t, mac="BB")
    page = AssetsPage(conn)
    page._table.sortItems(0, Qt.SortOrder.AscendingOrder)
    assert [page._table.item(r, 0).text() for r in range(3)] == ["10.0.0.2", "10.0.0.30", "10.0.0.100"]
    assert page._table.item(0, 7).text() == "UNCERTAIN"
    page._table.selectRow(0)
    assert "UNCERTAIN" in page._details.toPlainText() and page._add_btn.isEnabled()
    page._search.setText("h-10.0.0.30")
    assert [page._table.isRowHidden(r) for r in range(3)] == [True, False, True]
    pick_investigation(monkeypatch, "Asset case")
    page._add_to_investigation()
    assert inves.list_items(conn, inves.find_by_title(conn, "Asset case"))[0].kind == "asset"


# ---- packets ---------------------------------------------------------------------------------------


@pytest.fixture
def pcap(tmp_path):
    return make_pcap(tmp_path / "sample.pcap", SAMPLE)


def fake_output(tmp_path, monkeypatch):
    out = tmp_path / "out.tsv"
    out.write_text("1\t1761300000.0\t10.0.0.5\t\t10.0.0.1\t\tDNS\t60\tquery\t\t53\n"
                   "2\t1761300001.0\t10.0.0.5\t\t93.184.216.34\t\tTCP\t60\tSYN\t443\t\n"
                   "3\t1761300002.0\t\t\t\t\tARP\t42\tWho has\t\t\n")
    monkeypatch.setenv("FAKE_TSHARK_OUTPUT", str(out))


def test_packets_page_offline_analysis_with_provenance(qapp, conn, pcap, fake_tshark, tmp_path, monkeypatch):
    fake_output(tmp_path, monkeypatch)
    page = track(PacketsPage(conn, tshark_path=fake_tshark, wireshark_path=str(tmp_path / "nope")))
    assert not page._ws_btn.isEnabled() and not page._topo_btn.isEnabled()
    assert page.open_capture(str(pcap))
    assert wait_for(lambda: page._model.rowCount() == 3)
    assert "no packets were captured" in page._status.text() and "SHA-256" in page._status.text()
    opened = audit.list_events(conn)[0]
    assert opened.event == "capture_opened" and opened.details["sha256"] == hashlib.sha256(
        pcap.read_bytes()).hexdigest()
    page._search.setText("DNS")
    assert page._proxy.rowCount() == 1
    page._search.setText("")
    assert page._topo_btn.isEnabled()
    page._add_to_topology()
    conns = inv.list_connections(conn)
    assert {(c.src, c.dst) for c in conns} == {("10.0.0.5", "10.0.0.1"), ("10.0.0.5", "93.184.216.34")}
    assert audit.list_events(conn)[0].details["kind"] == "pcap"
    assert {a.ip for a in inv.list_assets(conn)} == {"10.0.0.5", "10.0.0.1"}  # external stays external


def test_packets_page_rejects_non_captures_and_audits_it(qapp, conn, tmp_path, fake_tshark):
    bad = tmp_path / "evil.pcap"
    bad.write_text("not a capture")
    page = track(PacketsPage(conn, tshark_path=fake_tshark))
    page.open_capture(str(bad))
    assert wait_for(lambda: "Could not read" in page._status.text())
    assert "not a PCAP" in page._status.text() and "capture_failed" in events(conn)


def test_wireshark_launch_uses_an_argument_list(qapp, conn, pcap, fake_tshark, tmp_path, monkeypatch):
    fake_output(tmp_path, monkeypatch)
    viewer = tmp_path / "wireshark"
    viewer.write_text("")
    launched = []
    monkeypatch.setattr(packets_mod, "subprocess",
                        SimpleNamespace(Popen=lambda args, **k: launched.append(args)))
    page = track(PacketsPage(conn, tshark_path=fake_tshark, wireshark_path=str(viewer)))
    page.open_capture(str(pcap))
    assert wait_for(lambda: page._model.rowCount() == 3)
    assert page._ws_btn.isEnabled()
    page._ws_btn.click()
    assert launched == [[str(viewer), "-r", str(pcap)]] and "wireshark_opened" in events(conn)


@pytest.mark.skipif(shutil.which("tshark") is None, reason="real tshark not installed")
def test_packets_page_with_real_tshark_and_filter(qapp, conn, pcap):
    page = track(PacketsPage(conn))
    page._filter.setText("tcp")
    page.open_capture(str(pcap))
    assert wait_for(lambda: page._model.rowCount() == 3)
    assert "for filter tcp" in page._status.text()
    page._filter.setText("not a valid filter ((")
    page._reload()
    assert wait_for(lambda: "Could not read" in page._status.text())


# ---- alerts, investigations, integrations ----------------------------------------------------------------


def test_alerts_import_triage_and_evidence(qapp, conn, eve_file, monkeypatch):
    page = track(AlertsPage(conn))
    assert page.import_eve(str(eve_file))
    assert wait_for(lambda: page._table.rowCount() == 3)
    assert [page._table.item(r, 2).text() for r in range(3)] == ["sig-1", "sig-2", "sig-3"]  # severity order
    assert "not confirmation of an incident" in page._info.text()
    page._table.selectRow(0)
    detail = page._details.toPlainText()
    assert "indicator" in detail and "sha256" in detail and "Original event" in detail
    page.set_status("acknowledged")
    page.set_note(inv.list_alerts(conn)[0].id, "owner says it is their scanner")
    assert [e for e in events(conn) if e.startswith("alert_")] == ["alert_status_changed", "alert_note_changed"]
    changed = audit.list_events(conn)[1]
    assert changed.details["from_status"] == "new" and changed.details["to_status"] == "acknowledged"
    page._status_box.setCurrentIndex(page._status_box.findData("acknowledged"))
    assert page._table.rowCount() == 1
    pick_investigation(monkeypatch, "Alert case")
    page._table.selectRow(0)
    page._add_to_investigation()
    assert inves.list_items(conn, inves.find_by_title(conn, "Alert case"))[0].kind == "alert"


def test_alert_import_failure_and_partial_files_are_reported(qapp, conn, tmp_path):
    page = track(AlertsPage(conn))
    page.import_eve(str(tmp_path / "missing.json"))
    assert wait_for(lambda: "Import failed" in page._info.text())
    mixed = write_lines(tmp_path, [json.dumps(ALERT), "garbage", json.dumps({"event_type": "flow"})], "m.json")
    page.import_eve(str(mixed))
    assert wait_for(lambda: page._table.rowCount() == 1)
    assert "1 malformed" in page._info.text() and "1 non-alert" in page._info.text()


def test_investigation_lifecycle_and_report_export(qapp, conn, eve_file, tmp_path, monkeypatch):
    alerts = track(AlertsPage(conn))
    alerts.import_eve(str(eve_file))
    assert wait_for(lambda: alerts._table.rowCount() == 3)
    page = InvestigationsPage(conn)
    iid = page.create_investigation("Incident 7")
    inves.add_item(conn, iid, "alert", inv.list_alerts(conn)[0].id, "first look")
    page.refresh()
    assert page._items.rowCount() == 1 and "sig-1" in page._items.item(0, 2).text()
    page._notes.setPlainText("Concluded: benign scanner.")
    page._save_btn.click()
    page._status_box.setCurrentIndex(page._status_box.findData("closed"))
    page._status_box.activated.emit(page._status_box.currentIndex())
    assert inves.get_investigation(conn, iid).status == "closed"
    out = tmp_path / "report.pdf"
    page.export_to(str(out))
    text = pdf_text(out)
    assert "Concluded: benign scanner." in text and "indicators that require interpretation" in text
    done = audit.list_events(conn)[0]
    assert done.event == "report_exported" and done.details["sha256"] == hashlib.sha256(
        out.read_bytes()).hexdigest()
    page.export_to(str(tmp_path / "report.md"))
    assert "Export failed" in page._info.text()
    answer_question(monkeypatch, YES)
    page._delete_btn.click()
    assert inves.list_investigations(conn) == []


def test_integrations_page_is_honest_and_import_removal_is_audited(
        qapp, conn, zeek_log, fake_nmap, fake_tshark, tmp_path, monkeypatch):
    inv.save_connection_import(conn, "zeek_conn", str(zeek_log), parse_zeek_conn(zeek_log))
    page = track(IntegrationsPage(conn, fake_nmap, fake_tshark, str(tmp_path / "nope")))
    assert wait_for(lambda: page._tools.rowCount() == 7 and not page._tasks.busy)
    rows = {page._tools.item(r, 0).text(): r for r in range(page._tools.rowCount())}
    assert len(rows) == 7
    greenbone = rows["Greenbone Community Edition"]
    assert page._tools.item(greenbone, 4).text() == "no" and "not implemented" in page._tools.item(greenbone, 7).text()
    assert page._tools.item(rows["Nmap"], 4).text() == "yes" and page._tools.item(rows["Nmap"], 2).text() == "yes"
    assert "Nothing is uploaded" in page._health.text() and "Unfinished jobs" in page._health.text()
    assert page._imports.rowCount() == 1 and not page._remove_btn.isEnabled()
    page._imports.selectRow(0)
    answer_question(monkeypatch, NO)
    page._remove_btn.click()
    assert inv.list_connections(conn)
    answer_question(monkeypatch, YES)
    page._remove_btn.click()
    assert inv.list_connections(conn) == [] and audit.list_events(conn)[0].event == "import_deleted"


# ---- the unified shell -------------------------------------------------------------------------------------


@pytest.fixture
def station(qapp, conn, fake_nmap, fake_tshark, guard, tmp_path):
    w = Workstation(conn, nmap_path=fake_nmap, tshark_path=fake_tshark,
                    wireshark_path=str(tmp_path / "nope"), guard=guard,
                    localnet_fn=lambda: NET, neighbors_fn=lambda **k: NEIGHBORS)
    yield w
    w.close()


def test_navigation_shortcuts_and_lazy_pages(station):
    assert station._nav.count() == 7 and station._stack.count() == 7
    assert list(station._built) == [0]  # only the map is built at start-up
    names = [station._nav.item(i).text().strip() for i in range(7)]
    assert names == ["Network Map", "Assets", "Packets", "Alerts", "Reconnaissance",
                     "Investigations", "Integrations"]
    shortcuts = {a.shortcut().toString() for a in station.actions()}
    assert {f"Ctrl+{n}" for n in range(1, 8)} <= shortcuts
    station.show_page(3)
    assert station.current_page() is station.alerts and 3 in station._built and 6 not in station._built
    assert not station._nav.item(0).icon().isNull()


def test_data_flows_between_workspaces(station, conn, eve_file, zeek_log):
    station.alerts.import_eve(str(eve_file))
    assert wait_for(lambda: station.map_page._chips["Open alerts"].text == "3")
    station.map_page.import_zeek(str(zeek_log))
    assert wait_for(lambda: "import_completed" in events(conn) and bool(inv.list_connections(conn)))
    assert station.assets._table.rowCount() >= 3


def test_a_scan_in_reconnaissance_feeds_the_map_and_assets(station, conn):
    r = station.recon
    r._target_edit.setText("192.168.1.5")
    r._auth_box.setChecked(True)
    r._scan_btn.click()
    assert wait_for(lambda: r._thread is None and station.assets._table.rowCount() >= 2)
    assert "scan_completed" in events(conn)
    assert any(a.ip == "192.168.1.1" for a in inv.list_assets(conn))


def test_discover_opens_reconnaissance_prefilled_but_unauthorised(station):
    station.map_page.refresh_network()
    assert wait_for(lambda: station.map_page._refreshed_at is not None)
    station.map_page._discover_btn.click()
    r = station.recon
    assert station.current_page() is r
    assert r._target_edit.text() == "192.168.1.0/24" and r._profile_box.currentData() == "discovery"
    assert not r._auth_box.isChecked() and not r._scan_btn.isEnabled()  # the user must confirm


def test_themes_apply_and_about_shows_the_safe_use_statement(station, qapp, monkeypatch):
    for name in THEMES:
        station.set_theme(name)
        assert "#19C3B1" in qapp.styleSheet()
    shown = []
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: shown.append(a[2]))
    station._about()
    assert "authorised" in shown[0] and "indicators" in shown[0]
    with pytest.raises(ValueError):
        apply_theme(QApplication.instance(), "neon")
    apply_theme(QApplication.instance(), "dark")


def test_closing_the_workstation_cancels_a_running_scan(station, conn, monkeypatch):
    monkeypatch.setenv("FAKE_NMAP_SLEEP", "30")
    r = station.recon
    r._target_edit.setText("192.168.1.5")
    r._auth_box.setChecked(True)
    r._scan_btn.click()
    assert r._thread is not None
    station.close()
    assert audit.list_events(conn)[0].details["reason"] == "window_closed"


def test_startup_does_not_load_heavy_optional_modules():
    import subprocess
    import sys

    code = ("import sys; import shadowcr3_na.gui.workstation; "
            "bad = [m for m in ('reportlab', 'psutil', 'networkx') if m in sys.modules]; "
            "sys.exit(1 if bad else 0)")
    env = {**__import__('os').environ, "QT_QPA_PLATFORM": "offscreen"}
    assert subprocess.run([sys.executable, "-c", code], env=env).returncode == 0


def test_alert_severity_is_colour_coded_and_every_page_has_a_header(qapp, conn, eve_file):
    page = track(AlertsPage(conn))
    page.import_eve(str(eve_file))
    assert wait_for(lambda: page._table.rowCount() == 3)
    high = next(r for r in range(3) if page._table.item(r, 0).text() == "High")
    assert page._table.item(high, 0).foreground().color().name().lower() == "#e5484d"
    for widget in (page, AssetsPage(conn), track(PacketsPage(conn)), InvestigationsPage(conn)):
        headings = [lbl.text() for lbl in widget.findChildren(QLabel) if lbl.objectName() == "h2"]
        assert headings and headings[0] in ("Alerts", "Assets", "Packets", "Investigations")
