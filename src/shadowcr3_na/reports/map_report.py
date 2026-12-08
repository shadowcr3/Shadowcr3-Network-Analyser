"""Branded PDF of the connection web: a vector diagram plus the device inventory."""
from __future__ import annotations

import os
from pathlib import Path

from reportlab.graphics.shapes import Circle, Drawing, Ellipse, Line, Rect, String
from reportlab.lib.colors import HexColor
from reportlab.lib.units import mm
from reportlab.platypus import Flowable, KeepTogether, Spacer

from shadowcr3_na import branding as b
from shadowcr3_na.core.export import ReportInfo
from shadowcr3_na.core.textutil import clean_text
from shadowcr3_na.core.wifimap import WifiMap, web_layout, web_rings

from .pdf import (
    CONTENT_W,
    build_pdf,
    data_table,
    facts,
    para,
    section,
    title_block,
    utc_now_text,
    write_pdf_atomic,
)

ROLE_COLOR = {"gateway": b.ROUTER, "self": b.SELF, "device": b.DEVICE, "external": b.EXTERNAL}
ROLE_R = {"gateway": 11.0, "self": 8.0, "device": 6.5, "external": 5.0}


def _label(text: str, limit: int = 16) -> str:
    cleaned = clean_text(text, 60).replace("\n", " ")
    return cleaned if len(cleaned) <= limit else cleaned[: limit - 1] + "."


def diagram(wmap: WifiMap, width: float = CONTENT_W, height: float = 118 * mm) -> Drawing:
    d = Drawing(width, height)
    d.add(Rect(0, 0, width, height, rx=6, ry=6, fillColor=HexColor(b.NAVY), strokeColor=None))
    raw = web_layout(wmap)
    xs, ys = [p[0] for p in raw.values()], [p[1] for p in raw.values()]
    left, right, top, bottom = min(xs) - 70, max(xs) + 70, min(ys) - 60, max(ys) + 70
    scale = min(width / (right - left), height / (bottom - top))
    ox = (width - (right - left) * scale) / 2 - left * scale
    oy = (height - (bottom - top) * scale) / 2
    pos = {k: (ox + x * scale, height - (oy + (y - top) * scale)) for k, (x, y) in raw.items()}
    cx, cy = ox + 500 * scale, height - (oy + (350 - top) * scale)
    for rx, ry in web_rings(wmap):
        d.add(Ellipse(cx, cy, rx * scale, ry * scale, fillColor=None, strokeColor=HexColor(b.ACCENT),
                      strokeWidth=0.4, strokeOpacity=0.2, strokeDashArray=[1.5, 3]))
    for e in wmap.edges:
        if e.a in pos and e.b in pos:
            (x1, y1), (x2, y2) = pos[e.a], pos[e.b]
            if e.kind == "observed":
                d.add(Line(x1, y1, x2, y2, strokeColor=HexColor("#7FB2FF"), strokeWidth=1.1,
                           strokeOpacity=0.85))
            else:
                d.add(Line(x1, y1, x2, y2, strokeColor=HexColor(b.ACCENT), strokeWidth=0.7,
                           strokeOpacity=0.6, strokeDashArray=[2, 3]))
    for n in wmap.nodes:
        x, y = pos[n.id]
        r = ROLE_R[n.role]
        op = 1.0 if n.present else 0.4
        d.add(Circle(x, y, r * 2.1, fillColor=HexColor(ROLE_COLOR[n.role]), strokeColor=None,
                     fillOpacity=0.13 * op))
        d.add(Circle(x, y, r, fillColor=HexColor(ROLE_COLOR[n.role]), strokeColor=HexColor("#FFFFFF"),
                     strokeWidth=0.5, fillOpacity=op, strokeOpacity=op))
        if n.is_new:
            d.add(Circle(x, y, r + 2.2, fillColor=None, strokeColor=HexColor(b.NEW), strokeWidth=0.7,
                         strokeDashArray=[1.5, 1.5]))
        d.add(String(x, y - r - 9, _label(n.label), fontName="Helvetica-Bold" if n.role in
                     ("gateway", "self") else "Helvetica", fontSize=7, textAnchor="middle",
                     fillColor=HexColor("#EAF2FF"), fillOpacity=max(op, 0.6)))
    legend = [(b.ROUTER, "Router"), (b.SELF, "This computer"), (b.DEVICE, "Device"),
              (b.EXTERNAL, "Internet")]
    for i, (color, text) in enumerate(legend):
        y = 12 + (len(legend) - i) * 9
        d.add(Circle(12, y + 2.5, 2.6, fillColor=HexColor(color), strokeColor=None))
        d.add(String(19, y, text, fontName="Helvetica", fontSize=6, fillColor=HexColor("#CBD6EA")))
    d.add(Line(8, 15, 16, 15, strokeColor=HexColor("#7FB2FF"), strokeWidth=1.1))
    d.add(String(19, 13, "observed conversation", fontName="Helvetica", fontSize=6,
                 fillColor=HexColor("#CBD6EA")))
    d.add(Line(8, 6, 16, 6, strokeColor=HexColor(b.ACCENT), strokeWidth=0.6, strokeDashArray=[2, 2]))
    d.add(String(19, 4, "inferred link (same network segment)", fontName="Helvetica", fontSize=6,
                 fillColor=HexColor("#CBD6EA")))
    return d


def _story(wmap: WifiMap) -> list[Flowable]:
    net, wifi = wmap.network, wmap.network.wifi
    name = (wifi.ssid if wifi and wifi.ssid else net.interface) or "Local network"
    story: list[Flowable] = title_block(
        "Network Map Report", f"{name}   |   {net.subnet or 'subnet unknown'}",
        f"Generated {utc_now_text()}   |   router {net.gateway or 'not detected'}   |   "
        f"this computer {net.local_ip or 'unknown'}")
    story.append(facts([
        ("Wi-Fi name", wifi.ssid if wifi and wifi.ssid else "Not connected over Wi-Fi"),
        ("Signal", f"{wifi.signal_percent}%" if wifi and wifi.signal_percent is not None else "-"),
        ("Router", net.gateway or "Not detected"),
        ("Devices online", str(wmap.online)), ("Devices known", str(wmap.known)),
        ("New devices", str(wmap.new))]))
    story += [Spacer(1, 17), *section("Connection map"), diagram(wmap), Spacer(1, 4),
              para(wmap.notice, "small", 400)]
    devices = [n for n in wmap.nodes if n.role != "external"]
    rows = []
    for n in devices:
        notes = [t for t, on in (("router", n.role == "gateway"), ("this computer", n.role == "self"),
                                 ("new", n.is_new), ("private MAC", n.private_mac),
                                 ("uncertain identity", n.uncertain)) if on]
        status = "online" if n.present else (
            f"last seen {n.last_seen:%Y-%m-%d}" if n.last_seen else "not seen recently")
        rows.append([n.ip or "-", n.hostname or "-", n.mac or "-", status,
                     f"{n.first_seen:%Y-%m-%d}" if n.first_seen else "-", ", ".join(notes) or "-"])
    story += [Spacer(1, 14), *section("Devices")]
    story.append(data_table(("IP address", "Name", "MAC", "Status", "First seen", "Notes"), rows,
                            (27, 34, 36, 28, 22, 27)) if rows else para("No devices known.", "muted"))
    return [KeepTogether([s]) if isinstance(s, Drawing) else s for s in story]


def build_map_pdf(wmap: WifiMap, path: str | os.PathLike[str]) -> ReportInfo:
    def build(tmp: os.PathLike[str]) -> None:
        net = wmap.network
        build_pdf(Path(tmp), _story(wmap), kind="Network map report",
                  short_title=f"Network map | {net.subnet or 'local network'}",
                  title="Network Map Report", subject="Devices on the local network and how they connect")

    return write_pdf_atomic(path, build)
