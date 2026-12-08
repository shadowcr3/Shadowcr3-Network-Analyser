import math
from datetime import datetime, timedelta, timezone

from shadowcr3_na.core.localnet import LocalNetwork
from shadowcr3_na.core.records import AssetRow, ConnectionRow
from shadowcr3_na.core.wifimap import (
    NOTICE,
    ROUTER_ID,
    build_wifi_map,
    map_signature,
    web_layout,
    web_rings,
)

T0 = datetime(2026, 10, 24, 10, 0, tzinfo=timezone.utc)
NET = LocalNetwork("wlan0", "192.168.1.23", "192.168.1.0/24", "192.168.1.1", "AA:BB:CC:00:00:02")


def asset(i, ip, **kw):
    return AssetRow(i, ip, kw.get("mac"), kw.get("vendor"), kw.get("host"),
                    kw.get("first", T0 - timedelta(days=30)), kw.get("last", T0 - timedelta(days=1)),
                    kw.get("sources", ("arp-table",)), kw.get("uncertain", False), kw.get("note"))


def conn(i, src, dst, proto="tcp", pk=10, by=1000):
    return ConnectionRow(i, src, dst, proto, 443, T0, T0, pk, by, 1, "observed", 1)


ASSETS = [asset(1, "192.168.1.1", host="router.lan", last=T0), asset(2, "192.168.1.20", mac="02:11:22:33:44:55"),
          asset(3, "192.168.1.30", host="tv.lan", first=T0 - timedelta(hours=1), last=T0),
          asset(4, "192.168.2.9"), asset(5, "10.9.9.9")]
CONNS = [conn(1, "192.168.1.30", "192.168.1.20"), conn(2, "192.168.1.20", "93.184.216.34"),
         conn(3, "192.168.1.30", "192.168.1.20", "udp", 5, 50)]


def build(**kw):
    return build_wifi_map(NET, ASSETS, CONNS, kw.pop("present", frozenset({"192.168.1.20"})),
                          now=T0, **kw)


def test_the_web_has_a_router_this_computer_and_only_local_devices():
    m = build()
    roles = {n.id: n.role for n in m.nodes}
    assert roles == {"192.168.1.1": "gateway", "192.168.1.23": "self",
                     "192.168.1.20": "device", "192.168.1.30": "device"}
    assert "192.168.2.9" not in roles and "10.9.9.9" not in roles  # other subnets are not on this Wi-Fi
    gw = next(n for n in m.nodes if n.role == "gateway")
    assert gw.label == "router.lan" and next(n for n in m.nodes if n.role == "self").label == "This computer"
    assert m.notice == NOTICE and "partial view" in m.notice


def test_links_are_labelled_by_evidence():
    m = build()
    kinds = {(e.a, e.b): e.kind for e in m.edges}
    assert kinds[("192.168.1.20", "192.168.1.30")] == "observed"
    assert kinds[("192.168.1.1", "192.168.1.20")] == "inferred"
    assert kinds[("192.168.1.1", "192.168.1.30")] == "inferred"
    assert kinds[("192.168.1.1", "192.168.1.23")] == "inferred"
    observed = next(e for e in m.edges if e.kind == "observed")
    assert observed.protocols == ("tcp", "udp") and observed.packets == 15 and observed.bytes == 1050


def test_presence_newness_and_private_macs():
    m = build()
    by = {n.id: n for n in m.nodes}
    assert by["192.168.1.20"].present and by["192.168.1.20"].private_mac  # in the ARP table; randomised MAC
    assert by["192.168.1.30"].present and by["192.168.1.30"].is_new        # seen recently; first seen 1 h ago
    assert by["192.168.1.1"].present and by["192.168.1.23"].present
    assert (m.online, m.known, m.new) == (4, 4, 1)
    stale = build(present=frozenset())
    assert not {n.id: n for n in stale.nodes}["192.168.1.20"].present and stale.online == 3


def test_filters_and_toggles():
    assert not any(e.kind == "inferred" for e in build(show_inferred=False).edges)
    assert not any(e.kind == "observed" for e in build(show_conversations=False).edges)
    ext = build(show_external=True)
    assert "93.184.216.34" in {n.id for n in ext.nodes} and "93.184.216.34" not in {
        n.id for n in build().nodes}
    assert any(e.b == "93.184.216.34" or e.a == "93.184.216.34" for e in ext.edges)
    hit = build(text="tv.lan")
    assert {n.id for n in hit.nodes} == {"192.168.1.1", "192.168.1.23", "192.168.1.30"}  # router + you stay
    assert build(text="zzz").known == 2


def test_unknown_router_gets_a_placeholder_centre():
    m = build_wifi_map(LocalNetwork(), [asset(1, "192.168.1.20")], [], now=T0)
    assert m.nodes[0].id == "192.168.1.20" and any(n.id == ROUTER_ID for n in m.nodes)
    centre = next(n for n in m.nodes if n.id == ROUTER_ID)
    assert centre.label == "Router (not detected)" and centre.role == "gateway"
    assert [(e.a, e.b) for e in m.edges] == [(ROUTER_ID, "192.168.1.20")]


def test_layout_is_deterministic_centred_and_never_overlaps():
    many = [asset(i, f"192.168.1.{i}") for i in range(2, 80)]
    m = build_wifi_map(NET, many, [], now=T0)
    a, b = web_layout(m), web_layout(m)
    assert a == b and set(a) == {n.id for n in m.nodes}
    assert a["192.168.1.1"] == (500.0, 350.0)
    pts = list(a.values())
    assert len(set(pts)) == len(pts)
    closest = min(math.dist(p, q) for i, p in enumerate(pts) for q in pts[i + 1:])
    assert closest > 95  # room for a label under every orb, however many devices
    top = a["192.168.1.23"]
    assert top[1] < 350 and abs(top[0] - 500) < 1e-6  # this computer sits at the top of the first ring


def test_rings_grow_with_the_number_of_devices():
    small = build_wifi_map(NET, [asset(2, "192.168.1.20")], [], now=T0)
    many = build_wifi_map(NET, [asset(i, f"192.168.1.{i}") for i in range(2, 80)], [], now=T0)
    assert len(web_rings(small)) == 1 and len(web_rings(many)) >= 4
    assert web_rings(many)[-1][0] > web_rings(small)[-1][0]


def test_signature_changes_only_when_the_map_changes():
    assert map_signature(build()) == map_signature(build())
    assert map_signature(build()) != map_signature(build(present=frozenset()))
