from __future__ import annotations

import sys
import time
from pathlib import Path

from PIL import Image
from PySide6.QtCore import QCoreApplication, QPoint, Qt
from PySide6.QtGui import QImage, QPainter, QPixmap
from PySide6.QtWidgets import QApplication

from shadowcr3_na.demo import DemoFeed, seed_demo
from shadowcr3_na.gui.theme import apply_theme
from shadowcr3_na.gui.workstation import Workstation
from shadowcr3_na.storage.db import connect

OUT = Path(__file__).resolve().parent.parent / "docs" / "demo"
FRAMES: list[Image.Image] = []
FPS = 8


def pump(seconds: float, window: Workstation | None = None, record: bool = False) -> None:
    end = time.monotonic() + seconds
    next_frame = 0.0
    while time.monotonic() < end:
        QCoreApplication.processEvents()
        time.sleep(0.01)
        if record and window is not None and time.monotonic() >= next_frame:
            FRAMES.append(to_image(snapshot(window)))
            next_frame = time.monotonic() + 1.0 / FPS


def snapshot(window: Workstation) -> QPixmap:
    pm = window.grab()
    palette = window._palette
    if palette.isVisible(): 
        overlay = palette.grab()
        painter = QPainter(pm)
        painter.setOpacity(palette.windowOpacity())
        painter.drawPixmap(QPoint((window.width() - palette.width()) // 2, 70), overlay)
        painter.end()
    return pm


def to_image(pm: QPixmap) -> Image.Image:
    img = pm.scaledToWidth(800, Qt.TransformationMode.SmoothTransformation).toImage()
    img = img.convertToFormat(QImage.Format.Format_RGB888)
    return Image.frombytes("RGB", (img.width(), img.height()), bytes(img.constBits()), "raw", "RGB",
                           img.bytesPerLine())


def shot(window: Workstation, name: str) -> None:
    snapshot(window).save(str(OUT / f"{name}.png"))


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    app = QApplication(sys.argv[:1])
    apply_theme(app, "dark")
    conn = connect(":memory:")
    seed_demo(conn)
    feed = DemoFeed()
    w = Workstation(conn, localnet_fn=feed.localnet, neighbors_fn=feed.neighbors, intro=True, demo=True)
    w.resize(1360, 840)
    w.show()
    pump(2.0, w, record=True)                      
    pump(3.0, w, record=True)                      
    shot(w, "01-network-map")
    w.map_page.focus_node("192.168.1.36")
    pump(1.6, w, record=True)
    shot(w, "02-device-card")
    w.map_page._alerts_btn.click()                  
    pump(1.0, w, record=True)
    w.alerts._table.selectRow(0)
    pump(0.8, w, record=True)
    shot(w, "03-alerts")
    w.alerts._map_btn.click()                       
    pump(1.4, w, record=True)
    feed.add_guest()                                
    w.map_page.refresh_network()
    pump(2.6, w, record=True)
    shot(w, "04-new-device-toast")
    w.open_palette()                                
    pump(0.6, w, record=True)
    w._palette.search.setText("gaming")
    pump(0.9, w, record=True)
    shot(w, "05-command-palette")
    w._palette.run_selected()
    pump(1.8, w, record=True)
    w.show_page(5)
    pump(1.2, w, record=True)
    w.investigations.select(1)
    pump(0.8, w, record=True)
    shot(w, "06-investigation")
    w.show_page(6)
    pump(1.2, w, record=True)
    shot(w, "07-integrations")
    w.show_page(0)
    apply_theme(app, "light")
    pump(1.5, w, record=True)
    shot(w, "08-light-theme")
    apply_theme(app, "dark")
    pump(0.6, w, record=True)
    w.map_page.export_to(str(OUT / "network-map-report.pdf"))
    w.investigations._current = 1
    w.close()
    small = [f.quantize(colors=80, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
             for f in FRAMES]
    small[0].save(OUT / "demo.gif", save_all=True, append_images=small[1:], duration=int(1000 / FPS),
                  loop=0, optimize=True, disposal=1)
    print(f"{len(FRAMES)} frames, {(OUT / 'demo.gif').stat().st_size / 1e6:.1f} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
