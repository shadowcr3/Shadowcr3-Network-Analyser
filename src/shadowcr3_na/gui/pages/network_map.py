from __future__ import annotations

import sqlite3
from collections.abc import Callable
from datetime import datetime, timedelta, timezone

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QHideEvent, QShowEvent
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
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
from .map_view import MapView

HIGHLIGHTS = ((24, "New in 24 hours"), (1, "New in 1 hour"), (168, "New in 7 days"), (0, "No highlight"))
ROLE_TEXT = {"gateway": "ROUTER", "self": "THIS COMPUTER", "device": "DEVICE", "external": "INTERNET"}


class Chip(QFrame):
    def __init__(self, label: str) -> None:
        super().__init__()
        self.setObjectName("chip")
        self._value = QLabel("-")
        self._value.setObjectName("chipValue")
        caption = QLabel(label.upper())
        caption.setObjectName("chipLabel")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 8, 14, 8)
        layout.setSpacing(0)
        layout.addWidget(self._value)
        layout.addWidget(caption)

    def set_value(self, text: str) -> None:
        self._value.setText(text)

    @property
    def text(self) -> str:
        return self._value.text()


def _primary(button: QPushButton) -> QPushButton:
    button.setProperty("primary", True)
    return button


class NetworkMapPage(QWidget):
    data_changed = Signal()
    scan_requested = Signal(str, str)  # target, profile (the user still confirms authorisation)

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
        self._snapshots = TaskRunner(self)
        self._imports = TaskRunner(self)

        # hero ----------------------------------------------------------------------------
        self._title = QLabel("Your network")
        self._title.setObjectName("h1")
        self._title.setTextFormat(Qt.TextFormat.PlainText)
        self._subtitle = QLabel("Detecting the local network...")
        self._subtitle.setObjectName("sub")
        self._subtitle.setTextFormat(Qt.TextFormat.PlainText)
        self._subtitle.setWordWrap(True)
        self._chips = {k: Chip(k) for k in ("Online", "Known", "New", "Open alerts")}
        self._refresh_btn = _primary(QPushButton("Refresh"))
        self._discover_btn = _primary(QPushButton("Discover devices"))
        self._export_btn = QPushButton("Export map (PDF)")
        hero = QFrame()
        hero.setObjectName("hero")
        left = QVBoxLayout()
        left.addWidget(self._title)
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

        # toolbar ---------------------------------------------------------------------------
        self._search = QLineEdit()
        self._search.setPlaceholderText("Search name, IP, MAC or vendor")
        self._search.setClearButtonEnabled(True)
        self._inferred = QCheckBox("Router links")
        self._inferred.setChecked(True)
        self._conversations = QCheckBox("Conversations")
        self._conversations.setChecked(True)
        self._external = QCheckBox("Internet endpoints")
        self._highlight = QComboBox()
        for hours, label in HIGHLIGHTS:
            self._highlight.addItem(label, hours)
        self._zeek_btn = QPushButton("Import Zeek log...")
        self._fit_btn = QPushButton("Fit")
        bar = QHBoxLayout()
        bar.addWidget(self._search, 1)
        for w in (self._inferred, self._conversations, self._external, self._highlight,
                  self._zeek_btn, self._fit_btn):
            bar.addWidget(w)

        # canvas + device card -----------------------------------------------------------------
        self._view = MapView()
        card = QFrame()
        card.setObjectName("card")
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
        self._scan_btn = QPushButton("Scan this device...")
        self._add_btn = QPushButton("Add to investigation...")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(18, 16, 18, 16)
        card_layout.addWidget(self._name)
        card_layout.addWidget(self._badge, 0, Qt.AlignmentFlag.AlignLeft)
        card_layout.addSpacing(6)
        card_layout.addLayout(self._form)
        card_layout.addWidget(self._notes)
        card_layout.addStretch(1)
        card_layout.addWidget(self._scan_btn)
        card_layout.addWidget(self._add_btn)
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
        self._discover_btn.clicked.connect(self._discover)
        self._export_btn.clicked.connect(self._export)
        self._fit_btn.clicked.connect(self._view.fit)
        self._zeek_btn.clicked.connect(self._choose_zeek)
        for w in (self._inferred, self._conversations, self._external):
            w.toggled.connect(lambda *_: self.refresh(force=True))
        self._search.textChanged.connect(lambda *_: self.refresh(force=True))
        self._highlight.currentIndexChanged.connect(lambda *_: self.refresh(force=True))
        self._view.node_selected.connect(self._on_node)
        self._view.edge_selected.connect(self._on_edge)
        self._view.selection_cleared.connect(self._on_cleared)
        self._scan_btn.clicked.connect(self._scan_device)
        self._add_btn.clicked.connect(self._add_to_investigation)
        self._snapshots.busy_changed.connect(self._on_busy)
        self._imports.busy_changed.connect(self._on_busy)
        self._on_cleared()
        self.refresh()

    # ---- live data ----------------------------------------

    def refresh_network(self) -> bool:
        def snapshot(_cancel: object) -> tuple[LocalNetwork, list[Neighbor]]:
            net = self._localnet_fn()
            return net, self._neighbors_fn(local_ip=net.local_ip)

        return self._snapshots.start(snapshot, self._on_snapshot, self._on_snapshot_failed)

    def _on_snapshot(self, result: tuple[LocalNetwork, list[Neighbor]]) -> None:
        net, neighbors = result
        now = datetime.now(timezone.utc)
        try:
            new_ips = inv.record_neighbors(self._conn, neighbors, now)
        except sqlite3.Error as exc:
            self._status.setText(f"Could not save the devices that were found: {exc}")
            new_ips = []
        self._network = net
        self._present = frozenset(n.ip for n in neighbors)
        self._refreshed_at = now
        self.refresh()
        if new_ips:
            self._status.setText(self._status.text() + f"  {len(new_ips)} new device(s) appeared.")
            self.data_changed.emit()

    def _on_snapshot_failed(self, category: str, message: str) -> None:
        self._status.setText(f"Could not read the local network ({category}): {message}")

    def _tick(self) -> None:
        if not self._snapshots.busy:
            self.refresh_network()

    # ---- map ----------------------------------------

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
        stamp = f"Updated {self._refreshed_at.astimezone():%H:%M:%S}. " if self._refreshed_at else ""
        self._status.setText(stamp + wmap.notice)
        self._discover_btn.setEnabled(scan_subnet(net) is not None)
        self._export_btn.setEnabled(bool(wmap.nodes))

    # ---- selection ----------------------------------------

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

    # ---- actions ----------------------------------------

    def _discover(self) -> None:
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

    def _choose_zeek(self) -> None:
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
                self._conn, "zeek_conn", path, result)  # type: ignore[arg-type]
        except sqlite3.Error as exc:
            self._status.setText(f"Import could not be saved: {exc}")
            return
        safe_audit(self._conn, "import_completed", import_id=import_id, kind="zeek_conn", path=path,
                   sha256=result.sha256, records=len(result.records),  # type: ignore[attr-defined]
                   rejected=result.rejected, truncated=result.truncated)  # type: ignore[attr-defined]
        self.refresh(force=True)
        self.data_changed.emit()

    def _export(self) -> None:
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
        self._status.setText(f"Map written to {info.path} (SHA-256 {info.sha256[:16]}...).")

    # ---- lifecycle ----------------------------------------

    def _on_busy(self, _busy: bool) -> None:
        busy = self._snapshots.busy or self._imports.busy
        self._progress.setVisible(busy)
        self._refresh_btn.setEnabled(not self._snapshots.busy)
        self._zeek_btn.setEnabled(not self._imports.busy)

    def showEvent(self, event: QShowEvent) -> None:  # noqa: N802
        super().showEvent(event)
        self._timer.start()
        if self._refreshed_at is None and not self._snapshots.busy:
            self.refresh_network()

    def hideEvent(self, event: QHideEvent) -> None:  # noqa: N802
        self._timer.stop()
        super().hideEvent(event)

    def shutdown(self) -> None:
        self._timer.stop()
        self._snapshots.shutdown()
        self._imports.shutdown()


__all__ = ["NetworkMapPage"]
