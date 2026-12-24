from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone

from shadowcr3_na.core.localnet import LocalNetwork, Neighbor, WifiInfo
from shadowcr3_na.core.records import AlertRecord, ConnectionRecord, ImportResult
from shadowcr3_na.storage import inventory as inv
from shadowcr3_na.storage import investigations as inves

DEMO_NETWORK = LocalNetwork(
    "Wi-Fi", "192.168.1.23", "192.168.1.0/24", "192.168.1.1", "AA:BB:CC:00:00:23",
    WifiInfo("Shadowcr3-Home", "A4:2B:B0:11:22:34", 87, "Wi-Fi", "802.11ax", 36))

# ip, hostname, mac, vendor, online
DEVICES = (
    ("192.168.1.1", "router.lan", "A4:2B:B0:11:22:33", "TP-Link", True),
    ("192.168.1.20", "pixel-8", "02:11:22:33:44:55", None, True),
    ("192.168.1.31", "living-room-tv", "D8:5D:4C:01:02:03", "Samsung", True),
    ("192.168.1.32", None, "3C:22:FB:AA:BB:CC", "Apple", True),
    ("192.168.1.33", "printer", "00:1B:A9:11:22:33", "Brother", True),
    ("192.168.1.34", "iphone-sam", "06:AA:BB:CC:DD:EE", None, True),
    ("192.168.1.36", "nas", "00:11:32:AA:BB:CC", "Synology", True),
    ("192.168.1.37", None, "B8:27:EB:12:34:56", "Raspberry Pi", False),
    ("192.168.1.38", "echo-dot", "FC:65:DE:01:02:03", "Amazon", True),
    ("192.168.1.40", "gaming-pc", "10:7B:44:AA:BB:CC", "ASUS", True),
    ("192.168.1.41", "thermostat", "64:16:66:11:22:33", "Google", True),
)
GUEST = ("192.168.1.58", "guest-phone", "2A:11:22:33:44:99")


class DemoFeed:
    def __init__(self) -> None:
        self._joined = False

    def localnet(self) -> LocalNetwork:
        return DEMO_NETWORK

    def neighbors(self, **_kw: object) -> list[Neighbor]:
        found = [Neighbor(ip, mac) for ip, _h, mac, _v, online in DEVICES if online]
        found.append(Neighbor("192.168.1.23", DEMO_NETWORK.own_mac or "AA:BB:CC:00:00:23"))
        if self._joined:
            found.append(Neighbor(GUEST[0], GUEST[2]))
        return found

    def add_guest(self) -> None:
        self._joined = True


def seed_demo(conn: sqlite3.Connection) -> None:
    now = datetime.now(timezone.utc)
    with conn:
        for ip, host, mac, vendor, online in DEVICES:
            old = now - timedelta(days=30)
            inv.upsert_asset(conn, ip, source="arp-table", first_seen=old, mac=mac, vendor=vendor,
                             hostname=host, last_seen=now if online else now - timedelta(hours=5))
        inv.upsert_asset(conn, "192.168.1.23", source="arp-table", first_seen=now - timedelta(days=30),
                         mac=DEMO_NETWORK.own_mac, last_seen=now)
        inv.upsert_asset(conn, "192.168.1.40", source="nmap-scan:demo", first_seen=now,
                         mac="10:7B:44:AA:BB:CC")
    flows = tuple(
        ConnectionRecord(s, d, "tcp", port, now - timedelta(minutes=8), now, pk, by, fl)
        for s, d, port, pk, by, fl in (
            ("192.168.1.40", "192.168.1.36", 445, 9000, 120_000_000, 14),
            ("192.168.1.31", "192.168.1.36", 8096, 2400, 36_000_000, 3),
            ("192.168.1.34", "192.168.1.20", 5353, 80, 9000, 6),
            ("192.168.1.23", "192.168.1.33", 9100, 120, 220_000, 2)))
    inv.save_connection_import(conn, "zeek_conn", "demo://zeek/conn.log",
                               ImportResult("zeek_conn", flows, 25, 0, 0, False, "d" * 64, 4096))
    alerts = tuple(
        AlertRecord(now - timedelta(minutes=m), "suricata", sig, sid, sev, cat, src, dst, "tcp", port, "{}")
        for m, sig, sid, sev, cat, src, dst, port in (
            (42, "ET MALWARE Suspicious outbound beacon", 2027865, 1, "A Network Trojan was detected",
             "192.168.1.40", "203.0.113.50", 443),
            (31, "ET SCAN Potential SSH Scan", 2001219, 2, "Attempted Information Leak",
             "192.168.1.37", "192.168.1.36", 22),
            (18, "ET POLICY Dropbox sync", 2012648, 3, "Potential Corporate Privacy Violation",
             "192.168.1.20", "162.125.1.1", 443),
            (7, "ET INFO Observed DNS over HTTPS", 2034567, 3, "Misc activity", "192.168.1.34",
             "1.1.1.1", 443)))
    inv.save_alert_import(conn, "demo://suricata/eve.json",
                          ImportResult("suricata_eve", alerts, 4, 0, 0, False, "e" * 64, 2048))
    case = inves.create_investigation(conn, "Suspicious beacon from gaming-pc")
    inves.update_investigation(conn, case, notes="Beacon-like traffic from the gaming PC at regular "
                               "intervals. Check running processes before concluding anything.")
    first = inv.list_alerts(conn)[0]
    inves.add_item(conn, case, "alert", first.id, "highest severity this week")
    pc = inv.asset_id_for_ip(conn, "192.168.1.40")
    if pc is not None:
        inves.add_item(conn, case, "asset", pc, "the device that raised it")
