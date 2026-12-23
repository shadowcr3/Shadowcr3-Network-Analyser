from __future__ import annotations

import sqlite3
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QHideEvent, QShowEvent
from PySide6.QtWidgets import (
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from shadowcr3_na.core.importers.zeek import parse_zeek_conn
from shadowcr3_na.core.localnet import (
    LocalNetwork,
    Neighbor,
    detect_local_network,
    read_neighbors,
    scan_subnet,
)
from shadowcr3_na.core.wifimap import MapNode, WifiMap, build_wifi_map, map_signature
from shadowcr3_na.storage import inventory as inv
from shadowcr3_na.storage import investigations as inves

from ..common import choose_investigation, confirm, plain_label, safe_audit
from ..tasks import TaskRunner
from ..widgets import BrandButton, HeroPanel, HudCard, LiveBadge, Segmented, SignalBars, StatTile, Toggle
from .map_view import MapView

HIGHLIGHTS = ((24, "24 h"), (1, "1 h"), (168, "7 d"), (0, "Off"))
ROLE_TEXT = {"gateway": "ROUTER", "self": "THIS COMPUTER", "device": "DEVICE", "external": "INTERNET"}


class NetworkMapPage(QWidget):
    data_changed = Signal()
    navigate = Signal(str)
    message = Signal(str, str, str, str)
    notification_changed = Signal()
    scan_requested = Signal(str, str)  

    def __init__(
        self,
        conn: sqlite3.Connection,
        localnet_fn: Callable[[], LocalNetwork] = detect_local_network,
        neighbors_fn: Callable[..., list[Neighbor]] = read_neighbors,
        interval_ms: int = 10_000,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._conn = conn
        self._localnet_fn = localnet_fn
        self._neighbors_fn = neighbors_fn
        self._network = LocalNetwork()
        self._present: frozenset[str] = frozenset()
        self._wmap: WifiMap | None = None
        self._selected: str | None = None
        self._refreshed_at: datetime | None = None
        self._unacknowledged_discoveries: set[str] = set()
        self._acknowledged_discoveries: set[str] = set()
        self._snapshots = TaskRunner(self)
        self._imports = TaskRunner(self)

        self._title = QLabel("Your network")
        self._title.setObjectName("h1")
        self._title.setTextFormat(Qt.TextFormat.PlainText)
        self._subtitle = QLabel("Detecting the local network...")
        self._subtitle.setObjectName("sub")
        self._subtitle.setTextFormat(Qt.TextFormat.PlainText)
        self._subtitle.setWordWrap(True)
        self._chips = {k: StatTile(k) for k in ("Online", "Known", "New", "Open alerts")}
        self._refresh_btn = BrandButton("Refresh", primary=True)
        self._discover_btn = BrandButton("Discover devices", primary=True)
        self._export_btn = BrandButton("Export map (PDF)")
        hero = HeroPanel()
        self._signal = SignalBars()
        self._live = LiveBadge()
        title_row = QHBoxLayout()
        title_row.setSpacing(12)
        title_row.addWidget(self._title)
        title_row.addWidget(self._signal)
        title_row.addStretch(1)
        title_row.addWidget(self._live)
        left = QVBoxLayout()
        left.addLayout(title_row)
        left.addWidget(self._subtitle)
        chips = QHBoxLayout()
        for chip in self._chips.values():
            chips.addWidget(chip)
        chips.addStretch(1)
        left.addLayout(chips)
        actions = QVBoxLayout()
        for b in (self._refresh_btn, self._discover_btn, self._export_btn):
            actions.addWidget(b)
        actions.addStretch(1)
        hero_layout = QHBoxLayout(hero)
        hero_layout.setContentsMargins(22, 18, 22, 18)
        hero_layout.addLayout(left, 1)
        hero_layout.addLayout(actions)

        self._search = QLineEdit()
        self._search.setPlaceholderText("Search name, IP, MAC or vendor")
        self._search.setClearButtonEnabled(True)
        self._inferred = Toggle("Router links")
        self._inferred.setChecked(True)
        self._conversations = Toggle("Conversations")
        self._conversations.setChecked(True)
        self._external = Toggle("Internet endpoints")
        self._highlight = Segmented()
        for hours, label in HIGHLIGHTS:
            self._highlight.addItem(label, hours)
        self._zeek_btn = BrandButton("Import Zeek log...")
        self._fit_btn = BrandButton("Fit")
        bar = QHBoxLayout()
        bar.addWidget(self._search, 1)
        for w in (self._inferred, self._conversations, self._external, self._highlight,
                  self._zeek_btn, self._fit_btn):
            bar.addWidget(w)

        self._view = MapView()
        card = HudCard()
        card.setMinimumWidth(290)
        card.setMaximumWidth(340)
        self._name = QLabel("Select a device")
        self._name.setObjectName("h2")
        self._name.setTextFormat(Qt.TextFormat.PlainText)
        self._name.setWordWrap(True)
        self._badge = QLabel("")
        self._badge.setObjectName("badge")
        self._badge.setTextFormat(Qt.TextFormat.PlainText)
        self._form = QFormLayout()
        self._form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        self._facts: dict[str, QLabel] = {}
        for key in ("IP address", "MAC", "Vendor", "Hostname", "First seen", "Last seen", "Sources"):
            caption = QLabel(key.upper())
            caption.setObjectName("kv")
            value = plain_label("-")
            self._facts[key] = value
            self._form.addRow(caption, value)
        self._notes = plain_label("Click a device to see what is known about it and where that "
                                  "evidence came from.")
        self._notes.setObjectName("muted")
        self._scan_btn = BrandButton("Scan")
        self._scan_btn.setToolTip("Pre-fill a scan of this device (you still confirm authorisation)")
        self._alerts_btn = BrandButton("Alerts")
        self._alerts_btn.setToolTip("Show the alerts that mention this device")
        self._assets_btn = BrandButton("Assets")
        self._assets_btn.setToolTip("Open this device in the asset inventory")
        self._add_btn = BrandButton("Investigate")
        self._add_btn.setToolTip("Add this device to an investigation")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(18, 16, 18, 16)
        card_layout.addWidget(self._name)
        card_layout.addWidget(self._badge, 0, Qt.AlignmentFlag.AlignLeft)
        card_layout.addSpacing(6)
        card_layout.addLayout(self._form)
        card_layout.addWidget(self._notes)
        card_layout.addStretch(1)
        grid = QGridLayout()
        grid.setSpacing(8)
        for i, button in enumerate((self._scan_btn, self._alerts_btn, self._assets_btn, self._add_btn)):
            grid.addWidget(button, i // 2, i % 2)
        card_layout.addLayout(grid)
        split = QSplitter(Qt.Orientation.Horizontal)
        split.addWidget(self._view)
        split.addWidget(card)
        split.setStretchFactor(0, 1)
        split.setCollapsible(0, False)

        self._progress = QProgressBar()
        self._progress.setRange(0, 0)
        self._progress.setTextVisible(False)
        self._progress.hide()
        self._status = plain_label()
        self._status.setObjectName("muted")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 12)
        layout.setSpacing(10)
        layout.addWidget(hero)
        layout.addLayout(bar)
        layout.addWidget(split, 1)
        layout.addWidget(self._progress)
        layout.addWidget(self._status)

        self._timer = QTimer(self)
        self._timer.setInterval(interval_ms)
        self._timer.timeout.connect(self._tick)
        self._refresh_btn.clicked.connect(self.refresh_network)
        self._discover_btn.clicked.connect(self.discover)
        self._export_btn.clicked.connect(self.export_dialog)
        self._fit_btn.clicked.connect(self._view.fit)
        self._zeek_btn.clicked.connect(self.choose_zeek)
        for w in (self._inferred, self._conversations, self._external):
            w.toggled.connect(lambda *_: self.refresh(force=True))
        self._search.textChanged.connect(lambda *_: self.refresh(force=True))
        self._highlight.currentIndexChanged.connect(lambda *_: self.refresh(force=True))
        self._view.node_selected.connect(self._on_node)
        self._view.edge_selected.connect(self._on_edge)
        self._view.selection_cleared.connect(self._on_cleared)
        self._scan_btn.clicked.connect(self._scan_device)
        self._alerts_btn.clicked.connect(lambda: self._jump("alerts"))
        self._assets_btn.clicked.connect(lambda: self._jump("assets"))
        self._add_btn.clicked.connect(self._add_to_investigation)
        self._snapshots.busy_changed.connect(self._on_busy)
        self._imports.busy_changed.connect(self._on_busy)
        self._on_cleared()
        self.refresh()

    def refresh_network(self) -> bool:
        def snapshot(_cancel: object) -> tuple[LocalNetwork, list[Neighbor]]:
            net = self._localnet_fn()
            return net, self._neighbors_fn(local_ip=net.local_ip)

        return self._snapshots.start(snapshot, self._on_snapshot, self._on_snapshot_failed)

    @property
    def notification_count(self) -> int:
        return len(self._unacknowledged_discoveries)

    def acknowledge_notifications(self) -> None:
        if not self._unacknowledged_discoveries:
            return
        self._acknowledged_discoveries.update(self._unacknowledged_discoveries)
        self._unacknowledged_discoveries.clear()
        self.notification_changed.emit()

    def record_discovery_notifications(self, ips: list[str]) -> None:
        changed = False
        for ip in ips:
            if ip in self._acknowledged_discoveries:
                continue
            if self.isVisible():
                self._acknowledged_discoveries.add(ip)
            elif ip not in self._unacknowledged_discoveries:
                self._unacknowledged_discoveries.add(ip)
                changed = True
        if changed:
            self.notification_changed.emit()

    def _on_snapshot(self, result: tuple[LocalNetwork, list[Neighbor]]) -> None:
        net, neighbors = result
        now = datetime.now(timezone.utc)
        try:
            new_ips = inv.record_neighbors(self._conn, neighbors, now)
        except sqlite3.Error as exc:
            self._status.setText(f"Could not save the devices that were found: {exc}")
            new_ips = []
        self.record_discovery_notifications(new_ips)
        self._live.set_state("live")
        self._network = net
        self._present = frozenset(n.ip for n in neighbors)
        self._refreshed_at = now
        self.refresh()
        if new_ips:
            total = inv.counts(self._conn)["assets"]
            if len(new_ips) == total:
                self.message.emit("Network discovered", f"Found {total} device(s) around your router.",
                                  "Open map", "map:")
            elif len(new_ips) == 1:
                self.message.emit("New device on your network", f"{new_ips[0]} just appeared.", "Review",
                                  f"map:{new_ips[0]}")
            else:
                self.message.emit(f"{len(new_ips)} new devices", ", ".join(new_ips[:3]), "Review",
                                  f"map:{new_ips[0]}")
            self.data_changed.emit()

    def _on_snapshot_failed(self, category: str, message: str) -> None:
        self._live.set_state("offline")
        self._status.setText(f"Could not read the local network ({category}): {message}")

    def _tick(self) -> None:
        if not self._snapshots.busy:
            self.refresh_network()

    def refresh(self, force: bool = False) -> None:
        hours = self._highlight.currentData()
        wmap = build_wifi_map(
            self._network, inv.list_assets(self._conn), inv.list_connections(self._conn),
            self._present, new_within=timedelta(hours=hours or 0),
            show_inferred=self._inferred.isChecked(), show_conversations=self._conversations.isChecked(),
            show_external=self._external.isChecked(), text=self._search.text())
        self._wmap = wmap
        self._view.show_map(wmap, map_signature(wmap), force)
        self._update_hero(wmap)
        if self._selected and not any(n.id == self._selected for n in wmap.nodes):
            self._on_cleared()

    def _update_hero(self, wmap: WifiMap) -> None:
        net = wmap.network
        wifi = net.wifi
        self._title.setText(wifi.ssid if wifi and wifi.ssid else "Your network")
        parts = []
        if wifi and wifi.signal_percent is not None:
            parts.append(f"Wi-Fi signal {wifi.signal_percent}%")
        if wifi and wifi.channel:
            parts.append(f"channel {wifi.channel}")
        if wifi and wifi.radio:
            parts.append(wifi.radio)
        if net.interface:
            parts.append(net.interface)
        if net.gateway:
            parts.append(f"router {net.gateway}")
        if net.local_ip:
            parts.append(f"this computer {net.local_ip}")
        if net.subnet:
            parts.append(net.subnet)
        self._subtitle.setText("  |  ".join(parts) or "Press Refresh to read the local network.")
        counts = inv.counts(self._conn)
        for key, value in (("Online", wmap.online), ("Known", wmap.known), ("New", wmap.new),
                           ("Open alerts", counts["alerts_open"])):
            self._chips[key].set_value(str(value))
        self._chips["Open alerts"].set_tone("warn" if counts["alerts_open"] else "normal")
        self._chips["New"].set_tone("ok" if wmap.new else "normal")
        self._signal.setVisible(wifi is not None)
        self._signal.set_percent(wifi.signal_percent if wifi else None)
        stamp = f"Updated {self._refreshed_at.astimezone():%H:%M:%S}. " if self._refreshed_at else ""
        self._status.setText(stamp + wmap.notice)
        self._discover_btn.setEnabled(scan_subnet(net) is not None)
        self._export_btn.setEnabled(bool(wmap.nodes))

    def _node(self, node_id: str) -> MapNode | None:
        return next((n for n in (self._wmap.nodes if self._wmap else ()) if n.id == node_id), None)

    def _on_node(self, node_id: str) -> None:
        node = self._node(node_id)
        if node is None:
            return
        self._selected = node_id
        self._name.setText(node.label)
        status = "ONLINE" if node.present else "NOT SEEN RECENTLY"
        self._badge.setText(f"{ROLE_TEXT[node.role]}  |  {status}")
        fmt = lambda d: f"{d.astimezone():%Y-%m-%d %H:%M}" if d else "-"  # noqa: E731
        for key, value in (("IP address", node.ip or "-"), ("MAC", node.mac or "-"),
                           ("Vendor", node.vendor or "-"), ("Hostname", node.hostname or "-"),
                           ("First seen", fmt(node.first_seen)), ("Last seen", fmt(node.last_seen)),
                           ("Sources", ", ".join(node.sources) or "-")):
            self._facts[key].setText(value)
        notes = []
        if node.role == "gateway":
            notes.append("Your router connects the devices on this network to the internet.")
        if node.private_mac:
            notes.append("Private (randomised) MAC address: common on phones and laptops using "
                         "Wi-Fi privacy, and it can change.")
        if node.uncertain:
            notes.append(f"Uncertain identity: {node.note or 'sources disagree about this device'}")
        if node.is_new:
            notes.append("First seen recently.")
        if node.ip and node.role != "gateway":
            notes.append("Its link to the router is inferred from sharing the network segment.")
        alerts = inv.alerts_for_ip(self._conn, node.ip) if node.ip else []
        if alerts:
            notes.append(f"{len(alerts)} imported alert(s) mention this address.")
        self._notes.setText("\n".join(notes) or "No additional notes.")
        self._scan_btn.setEnabled(bool(node.ip) and node.role in ("device", "gateway"))
        self._alerts_btn.setEnabled(node.ip is not None)
        self._assets_btn.setEnabled(node.ip is not None)
        self._add_btn.setEnabled(node.ip is not None and inv.asset_id_for_ip(self._conn, node.ip) is not None)

    def _on_edge(self, a: str, b: str) -> None:
        edge = next((e for e in (self._wmap.edges if self._wmap else ()) if (e.a, e.b) == (a, b)), None)
        if edge is None:
            return
        self._selected = None
        self._name.setText(f"{a}  to  {b}")
        self._badge.setText(f"{edge.kind.upper()} LINK")
        for key in self._facts:
            self._facts[key].setText("-")
        self._facts["Last seen"].setText(f"{edge.last_seen.astimezone():%Y-%m-%d %H:%M}"
                                         if edge.last_seen else "-")
        detail = [", ".join(edge.protocols) or "same network segment"]
        if edge.packets is not None:
            detail.append(f"{edge.packets} packets")
        if edge.bytes is not None:
            detail.append(f"{edge.bytes} bytes")
        self._facts["Sources"].setText(", ".join(detail))
        self._notes.setText("Observed from an imported capture or log." if edge.kind == "observed" else
                            "Inferred: both devices were seen on the same network segment. This does "
                            "not show how either one is physically connected.")
        self._scan_btn.setEnabled(False)
        self._add_btn.setEnabled(False)

    def _on_cleared(self) -> None:
        self._selected = None
        self._name.setText("Select a device")
        self._badge.setText("")
        for value in self._facts.values():
            value.setText("-")
        self._notes.setText("Click a device to see what is known about it and where that evidence "
                            "came from.")
        self._scan_btn.setEnabled(False)
        self._add_btn.setEnabled(False)

    def focus_node(self, ip: str) -> bool:
        if self._wmap is None or not any(n.id == ip for n in self._wmap.nodes):
            self._search.setText("")
            self.refresh(force=True)
        if self._view.select_node(ip):
            self._view.ping(ip)
            return True
        return False

    def _jump(self, where: str) -> None:
        node = self._node(self._selected) if self._selected else None
        if node is not None and node.ip:
            self.navigate.emit(f"{where}:{node.ip}")

    def discover(self) -> None:
        target = scan_subnet(self._network)
        if target:
            self.scan_requested.emit(target, "discovery")

    def _scan_device(self) -> None:
        node = self._node(self._selected) if self._selected else None
        if node and node.ip:
            self.scan_requested.emit(node.ip, "quick-ports")

    def _add_to_investigation(self) -> None:
        node = self._node(self._selected) if self._selected else None
        asset_id = inv.asset_id_for_ip(self._conn, node.ip) if node and node.ip else None
        if asset_id is None:
            return
        target = choose_investigation(self, self._conn)
        if target is None:
            return
        inves.add_item(self._conn, target, "asset", asset_id)
        safe_audit(self._conn, "investigation_item_added", investigation_id=target, source="map",
                   kind="asset", ref_id=asset_id)
        self.data_changed.emit()

    def choose_zeek(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Import Zeek conn.log", "",
                                              "Zeek logs (*.log *.json);;All files (*)")
        if path:
            self.import_zeek(path)

    def import_zeek(self, path: str) -> bool:
        return self._imports.start(
            lambda cancel: parse_zeek_conn(path, cancel=cancel),
            lambda result: self._saved(path, result),
            lambda category, message: self._status.setText(f"Import failed ({category}): {message}"),
            lambda: self._status.setText("Import cancelled."))

    def _saved(self, path: str, result: object) -> None:
        try:
            import_id = inv.save_connection_import(
                self._conn, "zeek_conn", path, result) 
        except sqlite3.Error as exc:
            self._status.setText(f"Import could not be saved: {exc}")
            return
        safe_audit(self._conn, "import_completed", import_id=import_id, kind="zeek_conn", path=path,
                   sha256=result.sha256, records=len(result.records),  
                   rejected=result.rejected, truncated=result.truncated)  
        self.refresh(force=True)
        self.message.emit("Conversations imported", f"{len(result.records)} observed link(s) added", 
                          "Show", "map:")
        self.data_changed.emit()

    def export_dialog(self) -> None:
        if self._wmap is None or not confirm(
                self, "Export map",
                "The map lists the devices, MAC addresses and Wi-Fi name of your network. Store it "
                "securely. Continue?"):
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export network map", "network-map.pdf",
                                              "PDF report (*.pdf)")
        if path:
            self.export_to(path)

    def export_to(self, path: str) -> None:
        if self._wmap is None:
            return
        from shadowcr3_na.reports.map_report import build_map_pdf

        try:
            info = build_map_pdf(self._wmap, path)
        except (OSError, ValueError) as exc:
            self._status.setText(f"Export failed: {exc}")
            return
        safe_audit(self._conn, "report_exported", kind="network_map", path=str(info.path),
                   sha256=info.sha256, size=info.size)
        self.message.emit("Map exported", Path(info.path).name, "", "")
        self._status.setText(f"Map written to {info.path} (SHA-256 {info.sha256[:16]}...).")

    def _on_busy(self, _busy: bool) -> None:
        busy = self._snapshots.busy or self._imports.busy
        if self._snapshots.busy:
            self._live.set_state("updating")
        self._progress.setVisible(busy)
        self._refresh_btn.setEnabled(not self._snapshots.busy)
        self._zeek_btn.setEnabled(not self._imports.busy)

    def showEvent(self, event: QShowEvent) -> None:  
        super().showEvent(event)
        self._timer.start()
        if self._refreshed_at is None and not self._snapshots.busy:
            self.refresh_network()

    def hideEvent(self, event: QHideEvent) -> None: 
        self._timer.stop()
        super().hideEvent(event)

    def shutdown(self) -> None:
        self._timer.stop()
        self._snapshots.shutdown()
        self._imports.shutdown()


__all__ = ["NetworkMapPage"]
