from __future__ import annotations

import logging
import sys
from collections.abc import Sequence

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QMessageBox

from shadowcr3_na.core.errors import StorageError
from shadowcr3_na.logging_setup import configure_logging
from shadowcr3_na.storage.db import connect

from .icons import brand_icon
from .theme import apply_theme
from .workstation import Workstation

log = logging.getLogger(__name__)


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    demo, intro = "--demo" in args, "--no-intro" not in args
    app = QApplication.instance() or QApplication(sys.argv[:1])
    assert isinstance(app, QApplication)
    app.setApplicationName("Shadowcr3 Network Analyzer")
    app.setWindowIcon(brand_icon())
    apply_theme(app, "dark")
    try:
        configure_logging()
    except OSError:
        pass 
    if demo:  
        from shadowcr3_na.demo import DemoFeed, seed_demo

        conn = connect(":memory:")
        seed_demo(conn)
        feed = DemoFeed()
        window = Workstation(conn, localnet_fn=feed.localnet, neighbors_fn=feed.neighbors,
                             intro=intro, demo=True)

        def guest_joins() -> None:
            feed.add_guest()
            window.map_page.refresh_network()

        QTimer.singleShot(14000, guest_joins)
    else:
        try:
            conn = connect()
        except StorageError as exc:
            log.error("history database unavailable: %s", exc)
            QMessageBox.critical(None, "History database", str(exc))
            return 1
        window = Workstation(conn, intro=intro)
    window.show()
    code = app.exec()
    conn.close()
    return code


if __name__ == "__main__":
    raise SystemExit(main())
