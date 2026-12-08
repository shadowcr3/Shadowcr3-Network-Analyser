import socket
from types import SimpleNamespace

import psutil

from shadowcr3_na.core import localnet as ln
from shadowcr3_na.core.localnet import (
    LocalNetwork,
    Neighbor,
    detect_local_network,
    is_private_mac,
    normalize_mac,
    parse_arp_unix,
    parse_arp_windows,
    parse_ip_neigh,
    parse_route_linux,
    parse_route_macos,
    parse_route_windows,
    parse_wifi_nmcli,
    parse_wifi_windows,
    read_neighbors,
    scan_subnet,
)

ARP_WIN = """
Interface: 192.168.1.23 --- 0x7
  Internet Address      Physical Address      Type
  192.168.1.1           a4-2b-b0-11-22-33     dynamic
  192.168.1.20          de-ad-be-ef-00-01     dynamic
  192.168.1.255         ff-ff-ff-ff-ff-ff     static
  224.0.0.22            01-00-5e-00-00-16     static
  239.255.255.250       01-00-5e-7f-ff-fa     static

Interface: 10.5.0.2 --- 0x9
  Internet Address      Physical Address      Type
  10.5.0.1              00-11-22-33-44-55     dynamic
"""
NEIGH = """192.168.1.1 dev wlan0 lladdr a4:2b:b0:11:22:33 REACHABLE
192.168.1.20 dev wlan0 lladdr de:ad:be:ef:00:01 STALE
192.168.1.99 dev wlan0  FAILED
192.168.1.7 dev wlan0 lladdr 02:00:00:00:00:07 DELAY
"""
ARP_UNIX = """? (192.168.1.1) at a4:2b:b0:11:22:33 [ether] on wlan0
? (192.168.1.5) at a:b:c:d:e:f on en0 ifscope [ethernet]
? (192.168.1.9) at (incomplete) on en0 ifscope [ethernet]
? (192.168.1.255) at ff:ff:ff:ff:ff:ff on en0 ifscope [ethernet]
"""
ROUTE_WIN = """
Active Routes:
Network Destination        Netmask          Gateway       Interface  Metric
          0.0.0.0          0.0.0.0      10.5.0.1        10.5.0.2     50
          0.0.0.0          0.0.0.0      192.168.1.1    192.168.1.23     25
        127.0.0.0        255.0.0.0         On-link         127.0.0.1    331
"""
WIFI_WIN = """
There is 1 interface on the system:

    Name                   : Wi-Fi
    Description            : Intel(R) Wi-Fi 6 AX201
    State                  : connected
    SSID                   : HomeNet
    BSSID                  : a4:2b:b0:11:22:34
    Radio type             : 802.11ax
    Channel                : 36
    Signal                 : 87%
"""


def test_mac_helpers():
    assert normalize_mac("a4-2b-b0-1-2-3") == "A4:2B:B0:01:02:03"
    assert normalize_mac("garbage") is None and normalize_mac("aa:bb:cc") is None
    assert is_private_mac("02:00:00:00:00:07") and not is_private_mac("A4:2B:B0:11:22:33")


def test_windows_arp_keeps_only_unicast_neighbours_of_the_active_interface():
    all_blocks = parse_arp_windows(ARP_WIN)
    assert {n.ip for n in all_blocks} == {"192.168.1.1", "192.168.1.20", "10.5.0.1"}
    mine = parse_arp_windows(ARP_WIN, "192.168.1.23")
    assert [(n.ip, n.mac, n.state) for n in mine] == [
        ("192.168.1.1", "A4:2B:B0:11:22:33", "dynamic"),
        ("192.168.1.20", "DE:AD:BE:EF:00:01", "dynamic")]


def test_linux_and_unix_neighbour_tables():
    assert [(n.ip, n.interface, n.state) for n in parse_ip_neigh(NEIGH)] == [
        ("192.168.1.1", "wlan0", "reachable"), ("192.168.1.20", "wlan0", "stale"),
        ("192.168.1.7", "wlan0", "delay")]
    unix = parse_arp_unix(ARP_UNIX)
    assert [(n.ip, n.mac) for n in unix] == [("192.168.1.1", "A4:2B:B0:11:22:33"),
                                              ("192.168.1.5", "0A:0B:0C:0D:0E:0F")]


def test_read_neighbors_dispatches_per_platform_and_dedupes():
    calls = []

    def runner(args):
        calls.append(list(args))
        return {"arp": ARP_WIN, "ip": NEIGH}[args[0]]

    assert [n.ip for n in read_neighbors(runner, "win32", "192.168.1.23")] == [
        "192.168.1.1", "192.168.1.20"]
    assert calls[-1] == ["arp", "-a"]
    assert [n.ip for n in read_neighbors(runner, "linux")][:2] == ["192.168.1.1", "192.168.1.7"]
    assert calls[-1] == ["ip", "-4", "neigh", "show"]
    assert read_neighbors(lambda a: "", "linux") == []


def test_default_routes():
    assert parse_route_windows(ROUTE_WIN).gateway == "192.168.1.1"  # lowest metric wins
    assert parse_route_windows(ROUTE_WIN).local_ip == "192.168.1.23"
    r = parse_route_linux("default via 192.168.1.1 dev wlan0 proto dhcp src 192.168.1.23 metric 600\n"
                          "default via 10.0.0.1 dev eth0 metric 100\n")
    assert (r.gateway, r.interface, r.local_ip) == ("10.0.0.1", "eth0", None)
    m = parse_route_macos("   route to: default\n    gateway: 192.168.1.1\n  interface: en0\n")
    assert (m.gateway, m.interface) == ("192.168.1.1", "en0")
    assert parse_route_windows("nothing") is None and parse_route_linux("") is None


def test_wifi_parsers():
    w = parse_wifi_windows(WIFI_WIN)
    assert (w.ssid, w.signal_percent, w.interface, w.channel, w.radio) == (
        "HomeNet", 87, "Wi-Fi", 36, "802.11ax")
    assert parse_wifi_windows(WIFI_WIN.replace("connected", "disconnected")) is None
    n = parse_wifi_nmcli(" :wlan1:40:Other\n*:wlan0:78:My\\:Net\n")
    assert (n.ssid, n.signal_percent, n.interface) == ("My:Net", 78, "wlan0")
    assert parse_wifi_nmcli(" :wlan0:40:Other\n") is None


def fake_psutil(addrs, up=True):
    mk = lambda f, a, m=None: SimpleNamespace(family=f, address=a, netmask=m)  # noqa: E731
    table = {name: [mk(socket.AF_INET, ip, mask), mk(psutil.AF_LINK, mac)]
             for name, (ip, mask, mac) in addrs.items()}
    stats = {name: SimpleNamespace(isup=up) for name in addrs}
    return (lambda: table, lambda: stats, psutil.AF_LINK)


def test_detects_the_interface_that_reaches_the_router():
    fns = fake_psutil({"eth0": ("10.5.0.2", "255.255.255.0", "aa-bb-cc-00-00-01"),
                       "wlan0": ("192.168.1.23", "255.255.255.0", "aa-bb-cc-00-00-02"),
                       "lo": ("127.0.0.1", "255.0.0.0", "00-00-00-00-00-00")})

    def runner(args):
        if args[0] == "route":
            return ROUTE_WIN
        return WIFI_WIN.replace("Wi-Fi", "wlan0")

    net = detect_local_network(runner, "win32", fns)
    assert (net.interface, net.local_ip, net.subnet, net.gateway) == (
        "wlan0", "192.168.1.23", "192.168.1.0/24", "192.168.1.1")
    assert net.own_mac == "AA:BB:CC:00:00:02" and net.wifi.ssid == "HomeNet"


def test_wifi_is_not_attached_when_another_adapter_is_used():
    fns = fake_psutil({"eth0": ("192.168.1.23", "255.255.255.0", "aa-bb-cc-00-00-01")})
    net = detect_local_network(lambda a: ROUTE_WIN if a[0] == "route" else WIFI_WIN, "win32", fns)
    assert net.interface == "eth0" and net.wifi is None  # Wi-Fi reports "Wi-Fi", not eth0


def test_detection_never_raises_and_degrades_gracefully():
    def boom():
        raise RuntimeError("no psutil")

    net = detect_local_network(lambda a: ROUTE_WIN, "win32", (boom, boom, None))
    assert net == LocalNetwork(gateway="192.168.1.1")
    assert detect_local_network(lambda a: "", "linux", fake_psutil({})) == LocalNetwork()
    real = detect_local_network()
    assert isinstance(real, LocalNetwork)


def test_scan_subnet_is_capped_to_a_slash_24():
    assert scan_subnet(LocalNetwork(local_ip="192.168.1.23", subnet="192.168.1.0/24")) == "192.168.1.0/24"
    assert scan_subnet(LocalNetwork(local_ip="10.4.7.9", subnet="10.0.0.0/8")) == "10.4.7.0/24"
    assert scan_subnet(LocalNetwork()) is None


def test_run_command_is_bounded_and_safe(monkeypatch):
    assert ln.run_command(["definitely-not-a-command-xyz"]) == ""
    import sys

    out = ln.run_command([sys.executable, "-c", "print('x' * 300000)"])
    assert 0 < len(out) <= 200_000


def test_neighbor_dataclass_is_hashable():
    assert len({Neighbor("1.1.1.1", "AA:AA:AA:AA:AA:AA"), Neighbor("1.1.1.1", "AA:AA:AA:AA:AA:AA")}) == 1
