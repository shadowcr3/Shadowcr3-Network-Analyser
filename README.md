# Shadowcr3 Network Analyzer

See the connection web of your Wi-Fi: your router at the centre, every device around it, how they
link, and what is known about each. A local-first desktop workstation with scoped Nmap scans, offline
packet analysis, Suricata and Zeek imports, alert triage and evidence-backed investigations, with
branded PDF reports. Python, PySide6, SQLite.

> **Use only on networks you own or have written permission to test.** The tool enforces a
> conservative scope and records your authorisation, but it cannot verify it. See
> [docs/SAFETY.md](docs/SAFETY.md).

## Workspaces

| Workspace | What it does |
|---|---|
| Network Map | The Wi-Fi connection web: router, this computer and devices, read passively from the ARP table; new and offline devices; observed conversations from imported logs; device cards with provenance; PDF export |
| Assets | Inventory from the ARP table, scans and imports; conflicting identities flagged as uncertain |
| Packets | Offline PCAP/PCAPNG inspection through TShark; open in Wireshark; add conversations to the map |
| Alerts | Import Suricata EVE JSON; triage with notes; severity colour-coded |
| Reconnaissance | Scoped, rate-limited Nmap scans with impact confirmation, history and PDF/CSV export |
| Investigations | Link evidence, write notes, export a branded PDF report |
| Integrations | Detected tools, imported evidence with hashes, policies, audit log |

## Status: v0.1.0

Implemented and tested (245 automated tests): everything above, plus an append-only audit log,
versioned migrations, cancellation and timeouts, partial-result labelling, redacted rotating logs,
light and dark themes, keyboard navigation (Ctrl+1 to Ctrl+7), lazy page loading for fast start-up.

Not implemented (listed honestly in Integrations): live packet capture, Greenbone and
SpiderFoot/Amass imports, plugins, scan-to-scan comparison. See [docs/ROADMAP.md](docs/ROADMAP.md).
Tested on Windows 11 and Linux; macOS is untested.

## Requirements

- Python 3.10+
- [Nmap](https://nmap.org/download) 7.80+ for scanning (Windows installer includes Npcap)
- [Wireshark/TShark](https://www.wireshark.org/download.html) for packet inspection (optional)

## Install and run

```
python -m venv .venv
.venv\Scripts\activate            # Linux: source .venv/bin/activate
pip install -e ".[gui]"
shadowcr3-na doctor               # verifies tools, privileges and storage
shadowcr3-na-gui                  # the workstation
```

## CLI

```
shadowcr3-na map --pdf network-map.pdf
shadowcr3-na scan 192.168.1.0/24 --i-am-authorised --confirm-high-impact --save --pdf report.pdf
shadowcr3-na history export 3 report.pdf
shadowcr3-na audit
```

Reports are PDF (human-readable) or CSV (spreadsheets). Exit codes: 0 ok, 2 invalid input or
missing authorisation, 3 out of scope, 4 tool missing, 5 timeout, 6 failure, 7 high-impact not
confirmed, 8 rate limited, 9 storage or audit unavailable, 130 interrupted.

## How the map gets its data

The map reads what your operating system already knows: the routing table (router), the ARP cache
(devices this computer has talked to recently) and the Wi-Fi status (name, signal). Nothing is sent
to the network. The ARP cache only holds recent neighbours, so use **Discover devices** to pre-fill a
scan of your subnet (you still confirm authorisation) for a fuller picture. Links to the router are
*inferred* from sharing the network segment and are drawn dashed; conversations from imported logs are
*observed* and drawn solid.

## Your data

Per user: `%LOCALAPPDATA%\shadowcr3-na\` (Windows) or `~/.local/share/shadowcr3-na/` (Linux);
override with `SHADOWCR3_NA_HOME`. Nothing is uploaded. Deletion is always explicit.

## Develop

```
pip install -e ".[gui,dev]"
python -m ruff check src tests
python -m mypy src
python -m pytest
```

## Known limitations

- The map is a partial view: devices that have not recently talked to this computer may be missing
- Wi-Fi name and signal are read with `netsh` (Windows, English) or `nmcli` (Linux); macOS is untested
- Scans: IPv4 only, one target per scan; the one-scan guard is per process
- Elevated features (ARP/MAC discovery via Nmap) need the whole app run as Administrator/root
- PDFs use standard fonts, so non-ASCII text in reports is replaced with `?`
- The audit log blocks accidental edits but is not tamper-proof against a privileged local user
- The Windows package script is provided but its output must be smoke-tested before release
