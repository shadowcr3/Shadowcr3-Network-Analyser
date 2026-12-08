"""The unified shell: branded sidebar, lazily built workspaces, themes and data refresh."""
from __future__ import annotations

import sqlite3
from collections.abc import Callable

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QAction, QActionGroup, QCloseEvent, QColor, QFont, QKeySequence, QPainter
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from shadowcr3_na import __version__
from shadowcr3_na import branding as brand
from shadowcr3_na.core.policy import DEFAULT_LIMITS, ScanGuard, ScanLimits
from shadowcr3_na.paths import data_root

from .icons import brand_icon, draw_icon
from .main_window import MainWindow
from .pages.alerts import AlertsPage
from .pages.assets import AssetsPage
from .pages.integrations import IntegrationsPage
from .pages.investigations import InvestigationsPage
from .pages.network_map import NetworkMapPage
from .pages.packets import PacketsPage
from .theme import THEMES, apply_theme

SAFE_USE = (
    "Only scan networks and devices you own or are explicitly authorised to assess. Imported "
    "alerts are indicators, not proof. Public or imported intelligence is not a live observation "
    "of your network. All data stays on this computer."
)
NAV = (("Network Map", "map"), ("Assets", "assets"), ("Packets", "packets"), ("Alerts", "alerts"),
       ("Reconnaissance", "recon"), ("Investigations", "investigations"),
       ("Integrations", "integrations"))


class BrandHeader(QWidget):
    """The CR3 mark and wordmark at the top of the sidebar."""

    def __init__(self) -> None:
        super().__init__()
        self.setFixedHeight(86)

    def paintEvent(self, _event: object) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(brand.ACCENT))
        p.drawRoundedRect(QRectF(20, 22, 40, 40), 10, 10)
        font = QFont()
        font.setBold(True)
        font.setPixelSize(14)
        p.setFont(font)
        p.setPen(QColor(brand.NAVY))
        p.drawText(QRectF(20, 22, 40, 40), int(Qt.AlignmentFlag.AlignCenter), "CR3")
        word = QFont()
        word.setBold(True)
        word.setPixelSize(17)
        word.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.8)
        p.setFont(word)
        p.setPen(QColor("#FFFFFF"))
        p.drawText(72, 41, brand.NAME)
        width = p.fontMetrics().horizontalAdvance(brand.NAME) + 8 * 1.8
        p.setPen(QColor(brand.ACCENT))
        p.drawText(int(72 + width - 8), 41, brand.NAME_ACCENT)
        small = QFont()
        small.setPixelSize(9)
        small.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 3.0)
        p.setFont(small)
        p.setPen(QColor(brand.BAND_TEXT))
        p.drawText(72, 57, "NETWORK ANALYZER")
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
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Shadowcr3 Network Analyzer {__version__}")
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
        side.setFixedWidth(224)
        self._nav = QListWidget()
        self._nav.setObjectName("nav")
        self._nav.setAccessibleName("Workspaces")
        self._nav.setIconSize(self._nav.iconSize() * 1.1)
        self._stack = QStackedWidget()
        for number, (title, kind) in enumerate(NAV, 1):
            item = QListWidgetItem(draw_icon(kind, brand.BAND_TEXT, 22), f"  {title}")
            item.setToolTip(f"{title}  (Ctrl+{number})")
            self._nav.addItem(item)
            self._stack.addWidget(QWidget())  # placeholder: the real page is built on first visit
            action = QAction(title, self)
            action.setShortcut(QKeySequence(f"Ctrl+{number}"))
            action.triggered.connect(lambda _=False, n=number - 1: self.show_page(n))
            self.addAction(action)
        note = QLabel("Local data only\nv" + __version__)
        note.setObjectName("sidebarNote")
        side_layout = QVBoxLayout(side)
        side_layout.setContentsMargins(0, 0, 0, 0)
        side_layout.setSpacing(0)
        side_layout.addWidget(BrandHeader())
        side_layout.addWidget(self._nav, 1)
        side_layout.addWidget(note)
        root = QWidget()
        row = QHBoxLayout(root)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        row.addWidget(side)
        row.addWidget(self._stack, 1)
        self.setCentralWidget(root)
        self._nav.currentRowChanged.connect(self._on_nav)
        self._build_menus()
        self.statusBar().showMessage(f"Local data: {data_root()}")
        self._nav.setCurrentRow(0)

    # ---- lazy pages ---------------------------------------------------------------------

    def _page(self, index: int) -> QWidget:
        if index not in self._built:
            page = self._factories[index]()
            placeholder = self._stack.widget(index)
            if placeholder is not None:
                self._stack.removeWidget(placeholder)
                placeholder.deleteLater()
            self._stack.insertWidget(index, page)
            self._built[index] = page
            if hasattr(page, "data_changed"):
                page.data_changed.connect(self.refresh_all)
            if isinstance(page, NetworkMapPage):
                page.scan_requested.connect(self._open_scan)
        return self._built[index]

    map_page = property(lambda self: self._page(0))
    assets = property(lambda self: self._page(1))
    packets = property(lambda self: self._page(2))
    alerts = property(lambda self: self._page(3))
    recon = property(lambda self: self._page(4))
    investigations = property(lambda self: self._page(5))
    integrations = property(lambda self: self._page(6))

    def show_page(self, index: int) -> None:
        self._nav.setCurrentRow(index)

    def current_page(self) -> QWidget:
        return self._page(self._stack.currentIndex())

    def _on_nav(self, row: int) -> None:
        if row < 0:
            return
        page = self._page(row)
        self._stack.setCurrentIndex(row)
        refresh = getattr(page, "refresh", None)
        if callable(refresh) and row != 4:
            refresh()

    def refresh_all(self) -> None:
        for index, page in self._built.items():
            refresh = getattr(page, "refresh", None)
            if callable(refresh) and index != 4:
                refresh()

    def _open_scan(self, target: str, profile: str) -> None:
        recon = self.recon
        recon.prefill(target, profile)  # type: ignore[attr-defined]
        self.show_page(4)

    # ---- menus -------------------------------------------------------------------------------

    def _build_menus(self) -> None:
        bar = self.menuBar()
        quit_action = bar.addMenu("&File").addAction("&Quit")
        quit_action.setShortcut(QKeySequence.StandardKey.Quit)
        quit_action.triggered.connect(self.close)
        view = bar.addMenu("&View")
        refresh = view.addAction("&Refresh all")
        refresh.setShortcut(QKeySequence("F5"))
        refresh.triggered.connect(self.refresh_all)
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

    def _about(self) -> None:
        QMessageBox.information(self, "Shadowcr3 Network Analyzer", SAFE_USE)

    # ---- lifecycle ------------------------------------------------------------------------------

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        for page in self._built.values():
            shutdown = getattr(page, "shutdown", None)
            if callable(shutdown):
                shutdown()
        super().closeEvent(event)
