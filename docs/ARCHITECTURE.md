# Architecture

```
src/shadowcr3_na/
  core/        no Qt, no SQLite: scope, policy, runner (Nmap adapter), parser, scanner, export (CSV),
               localnet (router, ARP, Wi-Fi), wifimap (the connection web), importers/ (Suricata
               EVE, Zeek, TShark), integrations, environment
  storage/     SQLite: db (migrations), repository (scans), inventory (assets, connections, alerts,
               imports), investigations, audit (append-only log)
  reports/     branded PDF reports (ReportLab): scan, investigation, network map
  gui/         PySide6: workstation (branded shell, lazy pages), pages/ (network_map + map_view,
               assets, packets, alerts, investigations, integrations), main_window (reconnaissance),
               icons, theme (one brand stylesheet), tasks, common
  cli.py, branding.py, paths.py, logging_setup.py
```

How the map works: `core.localnet` reads the routing table, ARP cache and Wi-Fi status in a background
task. The page stores neighbours as assets (`source: arp-table`), then `core.wifimap.build_wifi_map`
combines assets and observed conversations into nodes and evidence-labelled edges. `web_layout` places
the router in the centre and devices on elliptical rings spaced by arc length, so labels never collide
however many devices there are. The view rebuilds only when the map's signature changes.

Rules that keep it safe, testable and fast:

- Background tasks never touch widgets or the SQLite connection; results return as queued signals.
- `core` raises typed errors with a `category`; the core enforces policy itself.
- Pages are built on first visit; ReportLab and psutil load only when needed (tested).
- Animation and refresh timers run only while a view is visible.
- Schema changes are versioned migrations in one transaction with an automatic backup.
