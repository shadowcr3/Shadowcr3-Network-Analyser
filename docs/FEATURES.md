# Implemented features

Everything below exists in this repository and is covered by automated tests (file in the last column).

## Network Map
| Feature | Detail | Code | Tests |
|---|---|---|---|
| Passive local discovery | Router (routing table), devices (ARP cache), Wi-Fi name and signal; never raises, degrades to "not detected" | `core/localnet.py` | `test_localnet.py` |
| Connection web model | Router centre, this computer, devices; inferred vs observed links; new, offline and private-MAC flags | `core/wifimap.py` | `test_wifimap.py` |
| Collision-free layout | Elliptical rings spaced by arc length, any device count | `core/wifimap.py` | `test_wifimap.py` |
| Live canvas | Radar sweep, ripples, breathing router, staggered pop-in, data pulses on conversations, ping on new devices, compass ticks | `gui/pages/map_view.py` | `test_workstation.py` |
| Device card | Facts with provenance; links to scan, alerts, assets, investigation | `gui/pages/network_map.py` | `test_workstation.py`, `test_premium.py` |
| Filters | Search, router links, conversations, internet endpoints, new-in-window | `gui/pages/network_map.py` | `test_workstation.py` |
| Zeek import | `conn.log` TSV/JSON adds observed conversations | `core/importers/zeek.py` | `test_importers.py` |
| Map PDF + CLI | Branded diagram and device table; `shadowcr3-na map --pdf` | `reports/map_report.py`, `cli.py` | `test_pdf_reports.py`, `test_cli.py` |

## Assets, packets, alerts, investigations
| Feature | Code | Tests |
|---|---|---|
| Asset inventory with uncertain-identity detection (conflicting MACs) | `storage/inventory.py`, `gui/pages/assets.py` | `test_inventory.py` |
| Offline PCAP/PCAPNG via TShark (magic bytes, 100k packet cap, `-n`), Wireshark launch | `core/importers/tshark.py`, `gui/pages/packets.py` | `test_tshark.py` |
| Suricata EVE import, triage states, notes, severity pills, address filter | `core/importers/eve.py`, `gui/pages/alerts.py` | `test_importers.py`, `test_workstation.py` |
| Investigations: evidence links, notes, status, branded PDF | `storage/investigations.py`, `reports/investigation_report.py` | `test_investigations.py`, `test_pdf_reports.py` |

## Reconnaissance (Nmap)
| Feature | Code | Tests |
|---|---|---|
| Strict scope (RFC1918/loopback/link-local, at most 256 addresses), no arbitrary arguments | `core/scope.py`, `core/profiles.py` | `test_scope.py` |
| Impact assessment and confirmation, rate limit (250 pkts/s, 2 retries), one-scan guard | `core/policy.py` | `test_policy.py` |
| Argument-list execution, deadline, cancel, process-tree kill, 20 MB output cap, privilege-error classification | `core/runner.py`, `core/scanner.py` | `test_runner_scanner.py` |
| XML parsing with provenance (command, exit status, completeness, raw SHA-256) | `core/parser.py`, `core/models.py` | `test_parser.py` |
| History, CSV and PDF export | `storage/repository.py`, `core/export.py`, `reports/scan_report.py` | `test_storage.py`, `test_export.py` |

## Safety and integrity
Append-only audit log (database triggers), versioned migrations with automatic backup, WAL, redacted
rotating logs, interrupted-job detection, partial-result labelling. See [SAFETY.md](SAFETY.md).

## Interface
| Feature | Code | Tests |
|---|---|---|
| Custom widget kit: buttons with primary/secondary/destructive states, switches, segmented control, count-up stat tiles, signal bars, live badge, hand-painted nav rail with badges, pill table cells, empty states | `gui/widgets.py` | `test_premium.py` |
| **Graphite & Oxide Red** theme: tokens in one place, flat dark surfaces, restrained red; see [THEME.md](THEME.md) | `branding.py`, `gui/theme.py`, `gui/widgets.py` | `test_theme.py` |
| Animated page transitions, toast notifications, 1.7 s brand intro | `gui/overlays.py` | `test_premium.py` |
| **Ctrl+K command palette**: pages, actions, devices, alerts, investigations | `gui/overlays.py`, `gui/workstation.py` | `test_premium.py` |
| **One navigation scheme** (`map:`, `assets:`, `alerts:`, `alert:`, `investigation:`, `recon:`, `page:`) | `gui/workstation.py` | `test_premium.py` |
| Light and dark themes, system font selection, lazy page loading, idle timers paused when hidden | `gui/theme.py`, `gui/workstation.py` | `test_workstation.py` |
| Demo mode with synthetic data and a scripted recorder | `demo.py`, `scripts/capture_demo.py` | `test_premium.py` |

## Not implemented (shown honestly in Integrations)
Live capture, Greenbone and SpiderFoot/Amass imports, plugins, scan-to-scan comparison. See [ROADMAP.md](ROADMAP.md).
