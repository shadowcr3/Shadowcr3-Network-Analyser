"""The connection web: your router at the centre, devices around it, with links labelled by evidence.

Links to the router are INFERRED (a device seen on the same network segment); conversations
between devices are OBSERVED (from imported logs and captures). The map is always a partial
view and says so.
"""
from __future__ import annotations

import ipaddress
import math
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from .localnet import LocalNetwork, is_private_mac
from .records import AssetRow, ConnectionRow
from .scope import is_local_address

NOTICE = ("Devices seen on the local network (Wi-Fi and wired) from the ARP table, scans and "
          "imports. Links to the router are inferred from sharing the network segment. This is a "
          "partial view, not an authoritative map.")
ROUTER_ID = "router"
ROLES = ("gateway", "self", "device", "external")


@dataclass(frozen=True, slots=True)
class MapNode:
    id: str
    label: str
    role: str
    ip: str | None
    mac: str | None
    vendor: str | None
    hostname: str | None
    first_seen: datetime | None
    last_seen: datetime | None
    present: bool
    is_new: bool
    uncertain: bool
    private_mac: bool
    sources: tuple[str, ...]
    note: str | None


@dataclass(frozen=True, slots=True)
class MapEdge:
    a: str
    b: str
    kind: str  # inferred | observed
    protocols: tuple[str, ...]
    packets: int | None
    bytes: int | None
    last_seen: datetime | None


@dataclass(frozen=True, slots=True)
class WifiMap:
    network: LocalNetwork
    nodes: tuple[MapNode, ...]
    edges: tuple[MapEdge, ...]
    online: int
    known: int
    new: int
    notice: str = NOTICE


def _ip_key(ip: str) -> tuple[int, int | str]:
    try:
        addr = ipaddress.ip_address(ip)
        return (addr.version, int(addr))
    except ValueError:
        return (9, ip)


def build_wifi_map(
    network: LocalNetwork,
    assets: list[AssetRow],
    connections: list[ConnectionRow],
    present_ips: frozenset[str] | set[str] = frozenset(),
    *,
    now: datetime | None = None,
    new_within: timedelta = timedelta(hours=24),
    fresh_within: timedelta = timedelta(minutes=10),
    show_inferred: bool = True,
    show_conversations: bool = True,
    show_external: bool = False,
    text: str | None = None,
) -> WifiMap:
    now = now or datetime.now(timezone.utc)
    subnet = ipaddress.ip_network(network.subnet) if network.subnet else None
    by_ip = {a.ip: a for a in assets}

    def is_local(ip: str) -> bool:
        try:
            return ipaddress.ip_address(ip) in subnet if subnet else is_local_address(ip)
        except ValueError:
            return False

    def make(ip: str, role: str, node_id: str | None = None, label: str | None = None) -> MapNode:
        a = by_ip.get(ip)
        present = (role == "self" or ip in present_ips
                   or (a is not None and now - a.last_seen <= fresh_within))
        mac = a.mac if a else (network.own_mac if role == "self" else None)
        host = a.hostname if a else None
        return MapNode(
            id=node_id or ip, label=label or host or ip, role=role, ip=ip, mac=mac,
            vendor=a.vendor if a else None, hostname=host,
            first_seen=a.first_seen if a else None, last_seen=a.last_seen if a else None,
            present=present, is_new=bool(a and role == "device" and now - a.first_seen <= new_within),
            uncertain=bool(a and a.uncertain), private_mac=bool(mac and is_private_mac(mac)),
            sources=a.sources if a else (), note=a.note if a else None)

    nodes: dict[str, MapNode] = {}
    gateway_id = ROUTER_ID
    if network.gateway:
        gateway_id = network.gateway
        nodes[gateway_id] = make(network.gateway, "gateway", label=(
            by_ip[network.gateway].hostname if network.gateway in by_ip
            and by_ip[network.gateway].hostname else "Router"))
        if network.gateway not in by_ip:  # we are connected through it, so it is there
            nodes[gateway_id] = MapNode(**{**_asdict(nodes[gateway_id]), "present": True})
    else:
        nodes[ROUTER_ID] = MapNode(ROUTER_ID, "Router (not detected)", "gateway", None, None, None,
                                   None, None, None, True, False, False, False, (), None)
    if network.local_ip:
        nodes[network.local_ip] = make(network.local_ip, "self", label="This computer")
    for a in assets:
        if a.ip not in nodes and is_local(a.ip):
            nodes[a.ip] = make(a.ip, "device")
    pairs: dict[tuple[str, str], list[ConnectionRow]] = {}
    for c in connections:
        for end in (c.src, c.dst):
            if end not in nodes and show_external and not is_local(end):
                nodes[end] = MapNode(end, end, "external", end, None, None, None, None, None, True,
                                     False, False, False, (), None)
        if c.src in nodes and c.dst in nodes and c.src != c.dst:
            key = tuple(sorted((c.src, c.dst)))
            pairs.setdefault(key, []).append(c)  # type: ignore[arg-type]
    needle = (text or "").strip().lower()
    if needle:
        keep = {nid for nid, n in nodes.items() if n.role in ("gateway", "self") or any(
            needle in (v or "").lower() for v in (n.ip, n.label, n.mac, n.vendor, n.hostname))}
        nodes = {nid: n for nid, n in nodes.items() if nid in keep}
    edges: list[MapEdge] = []
    seen_pairs: set[tuple[str, str]] = set()
    if show_conversations:
        for (a_id, b_id), rows in sorted(pairs.items()):
            if a_id not in nodes or b_id not in nodes:
                continue
            packets = [r.packets for r in rows if r.packets is not None]
            sizes = [r.bytes for r in rows if r.bytes is not None]
            edges.append(MapEdge(a_id, b_id, "observed", tuple(sorted({r.protocol for r in rows})),
                                 sum(packets) if packets else None, sum(sizes) if sizes else None,
                                 max(r.last_seen for r in rows)))
            seen_pairs.add((a_id, b_id))
    if show_inferred:
        for nid, n in sorted(nodes.items(), key=lambda kv: _ip_key(kv[0])):
            if n.role in ("device", "self") and tuple(sorted((gateway_id, nid))) not in seen_pairs:
                edges.append(MapEdge(gateway_id, nid, "inferred", (), None, None, None))
    local = [n for n in nodes.values() if n.role != "external"]
    return WifiMap(network, tuple(sorted(nodes.values(), key=lambda n: _ip_key(n.id))), tuple(edges),
                   online=sum(n.present for n in local), known=len(local),
                   new=sum(n.is_new for n in local))


def _asdict(node: MapNode) -> dict:
    return {f: getattr(node, f) for f in MapNode.__slots__}  # type: ignore[attr-defined]


_RING_CAPACITY = (8, 16, 24, 32, 42, 50)


def ring_geometry(k: int) -> tuple[float, float]:
    """Half-width and half-height of ring k (0 = nearest the router)."""
    return 200.0 + 150.0 * k, 130.0 + 100.0 * k


def _rings(wmap: WifiMap) -> list[list[str]]:
    ring_nodes = [n for n in wmap.nodes if n.role == "self"] + [
        n for n in wmap.nodes if n.role == "device"]
    rings: list[list[str]] = [[]]
    for n in ring_nodes:
        if len(rings[-1]) >= _RING_CAPACITY[min(len(rings) - 1, len(_RING_CAPACITY) - 1)]:
            rings.append([])
        rings[-1].append(n.id)
    externals = [n.id for n in wmap.nodes if n.role == "external"]
    if externals:
        rings.append(externals) if rings[-1] else rings.__setitem__(-1, externals)
    return rings


def web_rings(wmap: WifiMap) -> list[tuple[float, float]]:
    return [ring_geometry(k) for k in range(len(_rings(wmap)))]


def _ellipse_points(rx: float, ry: float, n: int, half_step: bool) -> list[tuple[float, float]]:
    """n points spaced equally by ARC LENGTH (not angle), starting at the top of the ellipse."""
    samples = 720
    pts = [(rx * math.cos(-math.pi / 2 + 2 * math.pi * i / samples),
            ry * math.sin(-math.pi / 2 + 2 * math.pi * i / samples)) for i in range(samples + 1)]
    cumulative = [0.0]
    for i in range(1, len(pts)):
        cumulative.append(cumulative[-1] + math.dist(pts[i - 1], pts[i]))
    total = cumulative[-1]
    out: list[tuple[float, float]] = []
    j = 0
    for k in range(n):
        target = total * ((k + (0.5 if half_step else 0.0)) / n)
        while j < len(cumulative) - 2 and cumulative[j + 1] < target:
            j += 1
        span = cumulative[j + 1] - cumulative[j] or 1.0
        f = (target - cumulative[j]) / span
        out.append((pts[j][0] + f * (pts[j + 1][0] - pts[j][0]), pts[j][1] + f * (pts[j + 1][1] - pts[j][1])))
    return out


def web_layout(wmap: WifiMap, width: float = 1000.0, height: float = 700.0
               ) -> dict[str, tuple[float, float]]:
    """Router in the centre, this computer at the top of the first ring, devices on elliptical rings."""
    cx, cy = width / 2, height / 2
    pos: dict[str, tuple[float, float]] = {}
    gateway = next((n.id for n in wmap.nodes if n.role == "gateway"), None)
    if gateway:
        pos[gateway] = (cx, cy)
    for k, ids in enumerate(_rings(wmap)):
        rx, ry = ring_geometry(k)
        for nid, (dx, dy) in zip(ids, _ellipse_points(rx, ry, len(ids), k % 2 == 1)):
            pos[nid] = (cx + dx, cy + dy)
    return pos


def map_signature(wmap: WifiMap) -> int:
    """Cheap change detector so the view only rebuilds when something actually changed."""
    return hash((wmap.network, wmap.nodes, wmap.edges))
