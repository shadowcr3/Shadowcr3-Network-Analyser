"""Passive discovery of the local network: router, subnet, Wi-Fi name and ARP neighbours.

Everything here only reads state the operating system already holds (routing table, ARP
cache, Wi-Fi status). Commands run as argument lists with a timeout and bounded output.
"""
from __future__ import annotations

import ipaddress
import re
import socket
import subprocess
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

from .scope import is_local_address

CommandRunner = Callable[[Sequence[str]], str]
_MAX_OUTPUT = 200_000


def run_command(args: Sequence[str], timeout: float = 5.0) -> str:
    from .runner import _popen_kwargs

    try:
        proc = subprocess.run(list(args), capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=timeout, **_popen_kwargs())
    except (OSError, subprocess.SubprocessError):
        return ""
    return proc.stdout[:_MAX_OUTPUT]


@dataclass(frozen=True, slots=True)
class Neighbor:
    ip: str
    mac: str
    interface: str | None = None
    state: str | None = None


@dataclass(frozen=True, slots=True)
class Route:
    gateway: str
    interface: str | None = None  # name (Linux/macOS)
    local_ip: str | None = None  # source address (Windows/Linux)


@dataclass(frozen=True, slots=True)
class WifiInfo:
    ssid: str | None
    bssid: str | None = None
    signal_percent: int | None = None
    interface: str | None = None
    radio: str | None = None
    channel: int | None = None


@dataclass(frozen=True, slots=True)
class LocalNetwork:
    interface: str | None = None
    local_ip: str | None = None
    subnet: str | None = None
    gateway: str | None = None
    own_mac: str | None = None
    wifi: WifiInfo | None = None


# ---- addresses ----------------------------------------------------------------------


_MAC = re.compile(r"^[0-9a-fA-F]{1,2}([:-][0-9a-fA-F]{1,2}){5}$")


def normalize_mac(text: str) -> str | None:
    text = text.strip()
    if not _MAC.match(text):
        return None
    return ":".join(p.zfill(2) for p in re.split(r"[:-]", text)).upper()


def is_private_mac(mac: str) -> bool:
    """Locally administered bit set: typical of randomised ("private") Wi-Fi addresses."""
    try:
        return bool(int(mac.split(":")[0], 16) & 0x02)
    except (ValueError, IndexError):
        return False


def _usable(ip: str, mac: str) -> bool:
    try:
        addr = ipaddress.IPv4Address(ip)
    except ValueError:
        return False
    if addr.is_multicast or addr.is_unspecified or addr.is_loopback:
        return False
    first = int(mac.split(":")[0], 16)
    return mac not in ("FF:FF:FF:FF:FF:FF", "00:00:00:00:00:00") and not first & 0x01


# ---- ARP / neighbour table ---------------------------------------------------------------


def parse_arp_windows(text: str, local_ip: str | None = None) -> list[Neighbor]:
    out: list[Neighbor] = []
    iface_ip: str | None = None
    for line in text.splitlines():
        m = re.match(r"^\s*Interface:\s*(\d+\.\d+\.\d+\.\d+)", line)
        if m:
            iface_ip = m.group(1)
            continue
        m = re.match(r"^\s*(\d+\.\d+\.\d+\.\d+)\s+([0-9a-fA-F-]{11,17})\s+(\w+)", line)
        if not m or (local_ip and iface_ip and iface_ip != local_ip):
            continue
        mac = normalize_mac(m.group(2))
        if mac and _usable(m.group(1), mac):
            out.append(Neighbor(m.group(1), mac, iface_ip, m.group(3).lower()))
    return out


def parse_ip_neigh(text: str) -> list[Neighbor]:
    out: list[Neighbor] = []
    for line in text.splitlines():
        parts = line.split()
        if len(parts) < 4 or "lladdr" not in parts:
            continue
        mac = normalize_mac(parts[parts.index("lladdr") + 1])
        iface = parts[parts.index("dev") + 1] if "dev" in parts else None
        if mac and _usable(parts[0], mac):
            out.append(Neighbor(parts[0], mac, iface, parts[-1].lower()))
    return out


def parse_arp_unix(text: str) -> list[Neighbor]:
    out: list[Neighbor] = []
    for line in text.splitlines():
        m = re.search(r"\((\d+\.\d+\.\d+\.\d+)\)\s+at\s+([0-9a-fA-F:]{5,17})\s", line + " ")
        if not m:
            continue
        mac = normalize_mac(m.group(2))
        iface = re.search(r"\bon\s+(\S+)", line)
        if mac and _usable(m.group(1), mac):
            out.append(Neighbor(m.group(1), mac, iface.group(1) if iface else None, None))
    return out


def read_neighbors(runner: CommandRunner = run_command, platform: str | None = None,
                   local_ip: str | None = None) -> list[Neighbor]:
    platform = platform or sys.platform
    if platform == "win32":
        found = parse_arp_windows(runner(["arp", "-a"]), local_ip)
    elif platform.startswith("linux"):
        found = parse_ip_neigh(runner(["ip", "-4", "neigh", "show"]))
        if not found:
            found = parse_arp_unix(runner(["arp", "-an"]))
    else:
        found = parse_arp_unix(runner(["arp", "-an"]))
    unique = {n.ip: n for n in found}  # one entry per address
    return sorted(unique.values(), key=lambda n: ipaddress.IPv4Address(n.ip))


# ---- default route ------------------------------------------------------------------------


def parse_route_windows(text: str) -> Route | None:
    best: tuple[int, Route] | None = None
    for line in text.splitlines():
        m = re.match(r"^\s*0\.0\.0\.0\s+0\.0\.0\.0\s+(\d+\.\d+\.\d+\.\d+)\s+(\d+\.\d+\.\d+\.\d+)\s+(\d+)",
                     line)
        if m and (best is None or int(m.group(3)) < best[0]):
            best = (int(m.group(3)), Route(m.group(1), None, m.group(2)))
    return best[1] if best else None


def parse_route_linux(text: str) -> Route | None:
    best: tuple[int, Route] | None = None
    for line in text.splitlines():
        parts = line.split()
        if not parts or parts[0] != "default" or "via" not in parts:
            continue
        metric = int(parts[parts.index("metric") + 1]) if "metric" in parts else 0
        route = Route(parts[parts.index("via") + 1],
                      parts[parts.index("dev") + 1] if "dev" in parts else None,
                      parts[parts.index("src") + 1] if "src" in parts else None)
        if best is None or metric < best[0]:
            best = (metric, route)
    return best[1] if best else None


def parse_route_macos(text: str) -> Route | None:
    gw = re.search(r"gateway:\s*(\d+\.\d+\.\d+\.\d+)", text)
    iface = re.search(r"interface:\s*(\S+)", text)
    return Route(gw.group(1), iface.group(1) if iface else None) if gw else None


def default_route(runner: CommandRunner = run_command, platform: str | None = None) -> Route | None:
    platform = platform or sys.platform
    if platform == "win32":
        return parse_route_windows(runner(["route", "print", "-4"]))
    if platform.startswith("linux"):
        return parse_route_linux(runner(["ip", "-4", "route", "show", "default"]))
    return parse_route_macos(runner(["route", "-n", "get", "default"]))


# ---- Wi-Fi --------------------------------------------------------------------------------------


def parse_wifi_windows(text: str) -> WifiInfo | None:
    for block in re.split(r"\n\s*\n", text):
        fields: dict[str, str] = {}
        for line in block.splitlines():
            m = re.match(r"^\s*([^:]+?)\s*:\s*(.*?)\s*$", line)
            if m:
                fields[m.group(1).lower()] = m.group(2)
        if fields.get("state", "").lower() != "connected" or not fields.get("ssid"):
            continue
        signal = re.match(r"(\d+)", fields.get("signal", ""))
        channel = re.match(r"(\d+)", fields.get("channel", ""))
        return WifiInfo(fields["ssid"], fields.get("bssid"), int(signal.group(1)) if signal else None,
                        fields.get("name"), fields.get("radio type"),
                        int(channel.group(1)) if channel else None)
    return None


def parse_wifi_nmcli(text: str) -> WifiInfo | None:
    for line in text.splitlines():
        if not line.startswith("*:"):
            continue
        parts = re.split(r"(?<!\\):", line, maxsplit=3)
        if len(parts) == 4:
            _flag, device, signal, ssid = parts
            return WifiInfo(ssid.replace("\\:", ":") or None, None,
                            int(signal) if signal.isdigit() else None, device or None)
    return None


def wifi_info(runner: CommandRunner = run_command, platform: str | None = None) -> WifiInfo | None:
    platform = platform or sys.platform
    if platform == "win32":
        return parse_wifi_windows(runner(["netsh", "wlan", "show", "interfaces"]))
    if platform.startswith("linux"):
        return parse_wifi_nmcli(runner(["nmcli", "-t", "-f", "IN-USE,DEVICE,SIGNAL,SSID",
                                        "dev", "wifi"]))
    return None


# ---- the local network ----------------------------------------------------------------------


def scan_subnet(net: LocalNetwork) -> str | None:
    """The network to scan: the detected subnet, capped to the /24 around this computer."""
    if not net.local_ip:
        return None
    try:
        subnet = ipaddress.ip_network(net.subnet or f"{net.local_ip}/24", strict=False)
    except ValueError:
        return None
    if subnet.prefixlen < 24:
        subnet = ipaddress.ip_network(f"{net.local_ip}/24", strict=False)
    return str(subnet)


def _psutil() -> tuple[Callable[[], dict[str, Any]], Callable[[], dict[str, Any]], int | None]:
    import psutil

    return psutil.net_if_addrs, psutil.net_if_stats, getattr(psutil, "AF_LINK", None)


def detect_local_network(
    runner: CommandRunner = run_command, platform: str | None = None,
    psutil_fns: tuple | None = None,
) -> LocalNetwork:
    """Best-effort and never raises: unknown parts stay None."""
    try:
        route = default_route(runner, platform)
    except Exception:
        route = None
    gateway = route.gateway if route else None
    try:
        addrs_fn, stats_fn, link_family = psutil_fns or _psutil()
        addrs, stats = addrs_fn(), stats_fn()
    except Exception:
        return LocalNetwork(gateway=gateway)
    best: tuple[int, str, str, ipaddress.IPv4Network | ipaddress.IPv6Network] | None = None
    for iface, entries in addrs.items():
        st = stats.get(iface)
        if st is not None and not st.isup:
            continue
        for a in entries:
            if a.family != socket.AF_INET or not a.address or not a.netmask:
                continue
            if a.address.startswith("127.") or not is_local_address(a.address):
                continue
            try:
                subnet = ipaddress.ip_network(f"{a.address}/{a.netmask}", strict=False)
            except ValueError:
                continue
            score = (4 * bool(route and route.local_ip == a.address)
                     + 3 * bool(route and route.interface == iface)
                     + 2 * bool(gateway and ipaddress.ip_address(gateway) in subnet))
            if best is None or score > best[0]:
                best = (score, iface, a.address, subnet)
    if best is None:
        return LocalNetwork(gateway=gateway)
    _score, iface, ip, subnet = best
    mac = next((normalize_mac(a.address) for a in addrs[iface] if link_family is not None
                and a.family == link_family and a.address), None)
    try:
        wifi = wifi_info(runner, platform)
    except Exception:
        wifi = None
    if wifi and wifi.interface and wifi.interface != iface:
        wifi = None  # Wi-Fi is up, but this computer reaches the router over another adapter
    return LocalNetwork(iface, ip, str(subnet), gateway, mac, wifi)
