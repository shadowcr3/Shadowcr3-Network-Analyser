# Shadowcr3 Network Analyzer

![Shadowcr3 Network Analyzer demo](docs/demo/demo.gif)

See the connection web of your Wi-Fi: your router at the centre, every device around it, how they
link, and what is known about each, in a hand-drawn interface in a restrained *Graphite & Oxide Red* theme ([docs/THEME.md](docs/THEME.md)). A local-first desktop
workstation with scoped Nmap scans, offline packet analysis, Suricata and Zeek imports, alert triage and
evidence-backed investigations, all linked together and exportable as branded PDF reports.
Python, PySide6, SQLite. Nothing leaves your computer.

> **Use only on networks you own or have written permission to test.** The tool enforces a conservative
> scope and records your authorisation, but it cannot verify it. See [docs/SAFETY.md](docs/SAFETY.md).

## Try it in 30 seconds (no network, no data)

```
pip install -e ".[gui]"
shadowcr3-na-gui --demo        # a synthetic home network; a new device joins after 14 seconds
```

Press **Ctrl+K** and type `gaming`. Walk through [docs/DEMO.md](docs/DEMO.md) for a 3-minute tour.

## What you get

| Workspace | Highlights |
|---|---|
| **Network Map** | Router-centred Wi-Fi web read passively from the ARP table; new and offline devices; observed conversations with moving data pulses; device cards with provenance; PDF export |
| **Assets** | One inventory from ARP, scans and imports; conflicting identities flagged as uncertain |
| **Packets** | Offline PCAP/PCAPNG inspection with TShark; open in Wireshark; add conversations to the map |
| **Alerts** | Suricata EVE import, triage with notes, severity pills, filter by address |
| **Reconnaissance** | Scoped, rate-limited Nmap scans with impact confirmation, history, PDF/CSV export |
| **Investigations** | Link evidence, write notes, export an evidence-backed PDF |
| **Integrations** | What is installed, imported evidence with SHA-256, audit log |

Every tool links to every other: a device card jumps to its alerts, an alert to the map, evidence to
its source, and **Ctrl+K** reaches anything. Details: [docs/FEATURES.md](docs/FEATURES.md) and
[docs/USER_GUIDE.md](docs/USER_GUIDE.md).

## Install and run

Requires Python 3.10+, optionally [Nmap](https://nmap.org/download) (scans) and
[Wireshark/TShark](https://www.wireshark.org/download.html) (packets).

```
python -m venv .venv && .venv\Scripts\activate      # Linux/macOS: source .venv/bin/activate
pip install -e ".[gui,dev]"
shadowcr3-na doctor            # checks tools, privileges and storage
shadowcr3-na-gui               # the workstation
```

CLI: `shadowcr3-na map --pdf map.pdf`, `shadowcr3-na scan 192.168.1.0/24 --i-am-authorised --save --pdf r.pdf`,
`history`, `audit`, `doctor`. Exit codes are documented in [docs/USER_GUIDE.md](docs/USER_GUIDE.md).

Keyboard: `Ctrl+1..7` workspaces, `Ctrl+K` jump to anything, `F5` refresh, `Ctrl+Q` quit.

## Quality

277 automated tests (unit, storage, parsers, PDF content, CLI, and GUI behaviour driven offscreen),
`ruff` and `mypy` clean, versioned database migrations, an append-only audit log, cancellable and
time-limited external tools. Run them: `python -m ruff check src tests && python -m mypy src && python -m pytest`.

## Known limitations

- The map is a partial view: devices that have not recently talked to this computer may be missing
- Wi-Fi name and signal come from `netsh` (Windows, English) or `nmcli` (Linux); macOS is untested
- Scans: IPv4 only, one target per scan; the one-scan guard is per process
- Windows reading of `route`/`arp`/`netsh` is unit-tested against sample output but has not been run on a real machine by the author of this build; the PyInstaller script is untested
- PDFs use standard fonts, so non-ASCII text in reports becomes `?`
- The audit log blocks accidental edits but is not tamper-proof against a privileged local user
- No LICENSE file yet: choose one before publishing
