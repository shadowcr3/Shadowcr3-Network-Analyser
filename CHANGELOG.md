# Changelog

## 1.3.0

- **Graphite & Oxide Red theme** (docs/THEME.md): every colour defined once in `branding.py`; flat dark
  surfaces, restrained red (selection, activity, primary outlines); neutral network map; quiet status pills;
  light print PDFs with a graphite header band. Gradients, glows and decorative effects removed.
  Conformance tests cover the tokens, contrast, centralisation and the red budget.
- Hand-drawn widget kit (buttons with primary/secondary/destructive states, switches, segmented control,
  count-up tiles, painted navigation rail), page dissolve, toast notifications, brand intro
- Ctrl+K command palette and one navigation scheme linking every tool to every other
- Demo mode (`--demo`) with synthetic data and a scripted recorder (`scripts/capture_demo.py`)
- Network Map: the Wi-Fi connection web with the router at the centre, devices read passively from the ARP
  table, new and offline states, evidence-labelled links, device cards, search and filters, PDF export
- Assets, packet analysis (TShark), alerts (Suricata EVE), Zeek import, reconnaissance (Nmap),
  investigations and integrations workspaces
- Branded PDF reports for scans, investigations and the network map; CSV data export
- Safety: scope, impact confirmation, rate limits, append-only audit log, audit-first operation
- Fast start-up through lazy page loading; versioned migrations; redacted rotating logs
