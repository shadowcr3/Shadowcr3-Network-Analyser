from __future__ import annotations

import sqlite3
from collections.abc import Callable
from typing import Any, cast

from PySide6.QtCore import QRectF, Qt, QVariantAnimation
from PySide6.QtGui import (
    QAction,
    QActionGroup,
    QCloseEvent,
    QColor,
    QFont,
    QKeySequence,
    QLinearGradient,
    QPainter,
    QPaintEvent,
)
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QVBoxLayout,
    QWidget,
)

from shadowcr3_na import __version__
from shadowcr3_na import branding as brand
from shadowcr3_na.core.policy import DEFAULT_LIMITS, ScanGuard, ScanLimits
from shadowcr3_na.paths import data_root
from shadowcr3_na.storage import inventory as inv
from shadowcr3_na.storage import investigations as inves

from .icons import brand_icon
from .main_window import MainWindow
from .overlays import AnimatedStack, CommandPalette, Entry, IntroVeil, ToastManager
from .pages.alerts import AlertsPage
from .pages.assets import AssetsPage
from .pages.integrations import IntegrationsPage
from .pages.investigations import InvestigationsPage
from .pages.network_map import NetworkMapPage
from .pages.packets import PacketsPage
from .theme import THEMES, apply_theme
from .widgets import Backdrop, BrandButton, NavRail, aurora_gradient

SAFE_USE = (
    "Only scan networks and devices you own or are explicitly authorised to assess. Imported "
    "alerts are indicators, not proof. Public or imported intelligence is not a live observation "
    "of your network. All data stays on this computer."
)
NAV = (("Network Map", "map"), ("Assets", "assets"), ("Packets", "packets"), ("Alerts", "alerts"),
       ("Reconnaissance", "recon"), ("Investigations", "investigations"),
       ("Integrations", "integrations"))
MAP, ASSETS, PACKETS, ALERTS, RECON, INVESTIGATIONS, INTEGRATIONS = range(7)


class BrandHeader(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setFixedHeight(92)
        self._shine = -1.0
        self._anim = QVariantAnimation(self)
        self._anim.setStartValue(-0.4)
        self._anim.setEndValue(1.6)
        self._anim.setDuration(7000)
        self._anim.setLoopCount(-1)
        self._anim.valueChanged.connect(self._tick)

    def _tick(self, value: Any) -> None:
        self._shine = float(value)
        self.update()

    def showEvent(self, event: Any) -> None: 
        self._anim.start()
        super().showEvent(event)

    def hideEvent(self, event: Any) -> None:  
        self._anim.stop()
        super().hideEvent(event)

    def paintEvent(self, _event: QPaintEvent) -> None:  
        from . import theme
        c = theme.current()
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        tile = QRectF(20, 24, 42, 42)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(c["accent"]))
        p.drawRoundedRect(tile, 11, 11)
        if 0.0 < self._shine < 1.0:
            band = QLinearGradient(tile.left() + tile.width() * (self._shine - 0.3), tile.top(),
                                   tile.left() + tile.width() * (self._shine + 0.1), tile.bottom())
            band.setColorAt(0, QColor(255, 255, 255, 0))
            band.setColorAt(0.5, QColor(255, 255, 255, 120))
            band.setColorAt(1, QColor(255, 255, 255, 0))
            p.save()
            p.setClipRect(tile)
            p.fillRect(tile, band)
            p.restore()
        mark = QFont()
        mark.setBold(True)
        mark.setPixelSize(14)
        p.setFont(mark)
        p.setPen(QColor(c["nav"]))
        p.drawText(tile, int(Qt.AlignmentFlag.AlignCenter), "CR3")
        word = QFont()
        word.setBold(True)
        word.setPixelSize(17)
        word.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.8)
        p.setFont(word)
        p.setPen(QColor("#FFFFFF"))
        p.drawText(74, 44, brand.NAME)
        width = p.fontMetrics().horizontalAdvance(brand.NAME) + 6 * 1.8
        p.setPen(QColor(c["accent"]))
        p.drawText(int(74 + width), 44, brand.NAME_ACCENT)
        small = QFont()
        small.setPixelSize(9)
        small.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 3.0)
        p.setFont(small)
        p.setPen(QColor(c["band"]))
        p.drawText(74, 60, "NETWORK ANALYZER")
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(aurora_gradient(20, 200))
        p.drawRoundedRect(QRectF(20, self.height() - 4, 180, 2), 1, 1)
        p.end()


class Workstation(QMainWindow):
    def __init__(
        self,
        conn: sqlite3.Connection,
        nmap_path: str | None = None,
        tshark_path: str | None = None,
        wireshark_path: str | None = None,
        guard: ScanGuard | None = None,
        limits: ScanLimits = DEFAULT_LIMITS,
        localnet_fn: Callable | None = None,
        neighbors_fn: Callable | None = None,
        intro: bool = False,
        demo: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        suffix = "  |  DEMO DATA" if demo else ""
        self.setWindowTitle(f"Shadowcr3 Network Analyzer {__version__}{suffix}")
        self.setWindowIcon(brand_icon())
        self.resize(1360, 840)
        self._conn = conn
        map_kwargs: dict = {}
        if localnet_fn is not None:
            map_kwargs["localnet_fn"] = localnet_fn
        if neighbors_fn is not None:
            map_kwargs["neighbors_fn"] = neighbors_fn
        self._factories: list[Callable[[], QWidget]] = [
            lambda: NetworkMapPage(conn, **map_kwargs),
            lambda: AssetsPage(conn),
            lambda: PacketsPage(conn, tshark_path, wireshark_path),
            lambda: AlertsPage(conn),
            lambda: MainWindow(conn, nmap_path=nmap_path, guard=guard, limits=limits),
            lambda: InvestigationsPage(conn),
            lambda: IntegrationsPage(conn, nmap_path, tshark_path, wireshark_path),
        ]
        self._built: dict[int, QWidget] = {}

        side = QFrame()
        side.setObjectName("sidebar")
        side.setFixedWidth(232)
        self._nav = NavRail(list(NAV))
        self._stack = AnimatedStack()
        for number, (title, _kind) in enumerate(NAV, 1):
            self._stack.addWidget(QWidget())  
            action = QAction(title, self)
            action.setShortcut(QKeySequence(f"Ctrl+{number}"))
            action.triggered.connect(lambda _=False, n=number - 1: self.show_page(n))
            self.addAction(action)
        jump = BrandButton("Jump to...   Ctrl+K")
        jump.setToolTip("Search tools, devices, alerts and actions")
        jump.clicked.connect(self.open_palette)
        note = QLabel("Local data only  |  v" + __version__)
        note.setObjectName("sidebarNote")
        side_layout = QVBoxLayout(side)
        side_layout.setContentsMargins(0, 0, 0, 0)
        side_layout.setSpacing(0)
        side_layout.addWidget(BrandHeader())
        side_layout.addWidget(self._nav)
        side_layout.addStretch(1)
        wrap = QHBoxLayout()
        wrap.setContentsMargins(16, 0, 16, 10)
        wrap.addWidget(jump)
        side_layout.addLayout(wrap)
        side_layout.addWidget(note)
        content = Backdrop()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.addWidget(self._stack)
        self._content = content
        root = QWidget()
        row = QHBoxLayout(root)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        row.addWidget(side)
        row.addWidget(content, 1)
        self.setCentralWidget(root)
        self._toasts = ToastManager(content)
        self._palette = CommandPalette(self._palette_entries, self)
        palette_action = QAction("Jump to...", self)
        palette_action.setShortcut(QKeySequence("Ctrl+K"))
        palette_action.triggered.connect(self.open_palette)
        self.addAction(palette_action)
        self._nav.currentRowChanged.connect(self._on_nav)
        self._build_menus()
        self.statusBar().showMessage(f"Local data: {data_root()}")
        self._nav.setCurrentRow(0)
        self._update_badges()
        self._intro: IntroVeil | None = IntroVeil(root) if intro else None

    def _page(self, index: int) -> QWidget:
        if index not in self._built:
            page = self._factories[index]()
            placeholder = self._stack.widget(index)
            if placeholder is not None:
                self._stack.removeWidget(placeholder)
                placeholder.deleteLater()
            self._stack.insertWidget(index, page)
            self._built[index] = page
            for signal, slot in (("data_changed", self.refresh_all), ("navigate", self.goto),
                                 ("message", self._on_message)):
                if hasattr(page, signal):
                    getattr(page, signal).connect(slot)
            if hasattr(page, "notification_changed"):
                page.notification_changed.connect(self._update_badges)
            if isinstance(page, NetworkMapPage):
                page.scan_requested.connect(self._open_scan)
        return self._built[index]

    @property
    def map_page(self) -> NetworkMapPage:
        return cast(NetworkMapPage, self._page(MAP))

    @property
    def assets(self) -> AssetsPage:
        return cast(AssetsPage, self._page(ASSETS))

    @property
    def packets(self) -> PacketsPage:
        return cast(PacketsPage, self._page(PACKETS))

    @property
    def alerts(self) -> AlertsPage:
        return cast(AlertsPage, self._page(ALERTS))

    @property
    def recon(self) -> MainWindow:
        return cast(MainWindow, self._page(RECON))

    @property
    def investigations(self) -> InvestigationsPage:
        return cast(InvestigationsPage, self._page(INVESTIGATIONS))

    @property
    def integrations(self) -> IntegrationsPage:
        return cast(IntegrationsPage, self._page(INTEGRATIONS))

    def show_page(self, index: int) -> None:
        self._nav.setCurrentRow(index)

    def current_page(self) -> QWidget:
        return self._page(self._stack.currentIndex())

    def _on_nav(self, row: int) -> None:
        if row < 0:
            return
        page = self._page(row)
        self._stack.setCurrentIndex(row)
        if row == MAP and isinstance(page, NetworkMapPage):
            page.acknowledge_notifications()
        refresh = getattr(page, "refresh", None)
        if callable(refresh) and row != RECON:
            refresh()
        self._update_badges()

    def refresh_all(self) -> None:
        for index, page in self._built.items():
            refresh = getattr(page, "refresh", None)
            if callable(refresh) and index != RECON:
                refresh()
        self._update_badges()

    def _update_badges(self) -> None:
        self._nav.set_badge(ALERTS, inv.counts(self._conn)["alerts_open"], "warn")
        page = self._built.get(MAP)
        self._nav.set_badge(MAP, page.notification_count if isinstance(page, NetworkMapPage) else 0)

    def goto(self, target: str) -> bool:
        kind, _, ref = target.partition(":")
        if kind == "page" and ref.isdigit() and int(ref) < len(NAV):
            self.show_page(int(ref))
        elif kind == "map":
            self.show_page(MAP)
            if ref:
                self.map_page.focus_node(ref)
        elif kind == "assets":
            self.show_page(ASSETS)
            if ref:
                self.assets.focus_ip(ref)
        elif kind == "packets":
            self.show_page(PACKETS)
        elif kind == "alerts":
            self.show_page(ALERTS)
            self.alerts.filter_ip(ref)
        elif kind == "alert" and ref.isdigit():
            self.show_page(ALERTS)
            self.alerts.focus_alert(int(ref))
        elif kind == "recon":
            address, _, profile = ref.partition("|")
            self._open_scan(address, profile or "quick-ports")
        elif kind == "investigation" and ref.isdigit():
            self.show_page(INVESTIGATIONS)
            self.investigations.select(int(ref))
        elif kind == "integrations":
            self.show_page(INTEGRATIONS)
        else:
            return False
        return True

    def _open_scan(self, target: str, profile: str) -> None:
        self.recon.prefill(target, profile)
        self.show_page(RECON)

    def notify(self, title: str, body: str, action: str = "", target: str = "") -> None:
        def follow() -> None:
            self.goto(target)

        self._toasts.show(title, body, action if target else "", follow if target else None)

    def _on_message(self, title: str, body: str, action: str, target: str) -> None:
        self.notify(title, body, action, target)

    def open_palette(self) -> None:
        self._palette.open_over(self)

    def _run_action(self, page: int, action: Callable[[], object]) -> Callable[[], None]:
        def run() -> None:
            self.show_page(page)
            action()

        return run

    def _go(self, target: str) -> Callable[[], None]:
        def run() -> None:
            self.goto(target)

        return run

    def _palette_entries(self) -> list[Entry]:
        titles = [(t, k) for t, k in NAV]
        entries = [Entry(t, f"Open {t}  (Ctrl+{i})", k, self._go(f"page:{i - 1}"), "go open page")
                   for i, (t, k) in enumerate(titles, 1)]
        entries += [
            Entry("Refresh the network", "Read the router, devices and Wi-Fi again", "map",
                  self._run_action(MAP, lambda: self.map_page.refresh_network()), "update rescan"),
            Entry("Discover devices", "Pre-fill a scan of your subnet", "recon",
                  self._run_action(MAP, lambda: self.map_page.discover()), "scan find"),
            Entry("Import Suricata alerts", "Choose an EVE JSON file", "alerts",
                  self._run_action(ALERTS, lambda: self.alerts.choose_file()), "eve ids"),
            Entry("Import a Zeek log", "Add observed conversations to the map", "map",
                  self._run_action(MAP, lambda: self.map_page.choose_zeek()), "conn.log"),
            Entry("Open a packet capture", "Inspect a PCAP or PCAPNG file offline", "packets",
                  self._run_action(PACKETS, lambda: self.packets.choose_file()), "pcap wireshark"),
            Entry("Export the network map (PDF)", "A branded report of your devices", "map",
                  self._run_action(MAP, lambda: self.map_page.export_dialog()), "report pdf"),
            Entry("Theme: dark", "Switch the appearance", "integrations",
                  lambda: self.set_theme("dark"), "appearance"),
            Entry("Theme: light", "Switch the appearance", "integrations",
                  lambda: self.set_theme("light"), "appearance"),
            Entry("Safe use and about", "How this tool should be used", "alerts", self._about, "help"),
        ]
        for a in inv.list_assets(self._conn, 150):
            entries.append(Entry(a.hostname or a.ip, f"{a.ip}   {a.mac or 'no MAC'}   device", "map",
                                 self._go(f"map:{a.ip}"), f"{a.ip} {a.mac or ''} {a.vendor or ''}"))
        for al in inv.list_alerts(self._conn, limit=100):
            entries.append(Entry(al.signature, f"{al.src or '?'} to {al.dst or '?'}   alert", "alerts",
                                 self._go(f"alert:{al.id}"),
                                 f"{al.src or ''} {al.dst or ''} {al.category or ''}"))
        for i in inves.list_investigations(self._conn)[:50]:
            entries.append(Entry(i.title, f"investigation   {i.status}", "investigations",
                                 self._go(f"investigation:{i.id}"), "case"))
        return entries

    def _build_menus(self) -> None:
        bar = self.menuBar()
        quit_action = bar.addMenu("&File").addAction("&Quit")
        quit_action.setShortcut(QKeySequence.StandardKey.Quit)
        quit_action.triggered.connect(self.close)
        view = bar.addMenu("&View")
        refresh = view.addAction("&Refresh all")
        refresh.setShortcut(QKeySequence("F5"))
        refresh.triggered.connect(self.refresh_all)
        view.addAction("&Jump to...").triggered.connect(self.open_palette)
        theme_menu = view.addMenu("&Theme")
        group = QActionGroup(self)
        group.setExclusive(True)
        for name in THEMES:
            action = theme_menu.addAction(name.capitalize())
            action.setCheckable(True)
            action.setChecked(name == "dark")
            group.addAction(action)
            action.triggered.connect(lambda _=False, n=name: self.set_theme(n))
        bar.addMenu("&Help").addAction("&Safe use and about").triggered.connect(self._about)

    def set_theme(self, name: str) -> None:
        app = QApplication.instance()
        if isinstance(app, QApplication):
            apply_theme(app, name)
            self._content.update()

    def _about(self) -> None:
        QMessageBox.information(self, "Shadowcr3 Network Analyzer", SAFE_USE)

    def closeEvent(self, event: QCloseEvent) -> None:  
        for page in self._built.values():
            shutdown = getattr(page, "shutdown", None)
            if callable(shutdown):
                shutdown()
        super().closeEvent(event)
