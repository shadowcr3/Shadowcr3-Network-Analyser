# Architecture

```
src/shadowcr3_na/
  core/        no Qt, no SQLite: scope, policy, runner (Nmap adapter), parser, scanner, export (CSV),
               localnet (router, ARP, Wi-Fi), wifimap (the connection web), importers/ (Suricata
               EVE, Zeek, TShark), integrations, environment
  storage/     SQLite: db (migrations), repository (scans), inventory (assets, connections, alerts,
               imports), investigations, audit (append-only log)
  reports/     branded PDF reports (ReportLab): scan, investigation, network map
  gui/         PySide6: workstation (shell, navigation, palette), widgets (custom-painted kit),
               overlays (transitions, toasts, palette, intro), pages/ (network_map + map_view, assets,
               packets, alerts, investigations, integrations), main_window (reconnaissance), icons,
               theme (stylesheet + colours for painted widgets), tasks, common
  demo.py      synthetic network for demo mode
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

## The interface layer

- `gui/widgets.py` draws every control itself from `theme.current()` and the tokens in `branding.py`, so one
  colour change restyles buttons, switches, tiles, the nav rail and table pills (see THEME.md). Animations are short
  `QVariantAnimation`s that only run while a control changes state; decoration is cached to pixmaps.
- `gui/overlays.py` holds the page dissolve (a snapshot veil), toast manager, command palette (`rank()` is
  a pure function) and intro. `overlays.MOTION = False` turns the transitions off.
- Navigation: pages emit `navigate(str)` and `message(title, body, action, target)`; the `Workstation`
  resolves targets in one place (`goto`) so every tool can link to every other without knowing about it.
- The map canvas caches gradients, fonts and the legend, rebuilds only when the map signature changes, and
  its timer runs only while visible.
