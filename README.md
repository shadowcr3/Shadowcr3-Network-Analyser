# Shadowcr3 Network Analyzer

![Shadowcr3 Network Analyzer demo](docs/demo/demo.gif)

See all the devices connected to your Wi-Fi network in one place.

The router appears in the centre, with connected devices around it. You can see how devices communicate, what information is available about them, and how they connect to each other.

Shadowcr3 Network Analyzer is a desktop application designed for network monitoring, security analysis and investigations.

It includes network maps, Nmap scanning, offline packet analysis, Suricata and Zeek imports, security alerts, and PDF reports.

Everything runs locally on your computer. Your data is never sent anywhere.

The application uses a hand-drawn interface with a simple **Graphite & Oxide Red** theme. See [docs/THEME.md](docs/THEME.md).

> **Important:** Only use this tool on networks you own or have permission to test. The application limits scanning to an approved scope and records your permission, but it cannot verify whether you actually have permission. Read [docs/SAFETY.md](docs/SAFETY.md).

## Try it in 30 Seconds

You can try the application without connecting to a real network or using real data.

Install the application:

```bash
pip install -e ".[gui]"
```

Start the demo:

```bash
shadowcr3-na-gui --demo
```

This opens a sample home network. A new device will automatically appear after 14 seconds.

Press **Ctrl+K** and type `gaming` to explore the application.

For a complete 3-minute introduction, read [docs/DEMO.md](docs/DEMO.md).

## Features

| Workspace | What it does |
|---|---|
| **Network Map** | Shows your router and connected devices. Displays new and offline devices, network connections and data activity. You can also export the map as a PDF. |
| **Assets** | Keeps a list of devices found through network information, scans and imported files. Highlights devices with conflicting information. |
| **Packets** | Opens and analyses saved PCAP and PCAPNG files using TShark. You can also open them in Wireshark and add network conversations to the map. |
| **Alerts** | Imports Suricata alerts. You can review alerts, add notes, filter by IP address and check their severity. |
| **Reconnaissance** | Runs controlled Nmap scans with speed limits and confirmation before scanning. Keeps scan history and supports PDF and CSV exports. |
| **Investigations** | Lets you connect evidence, write notes and create PDF reports based on your findings. |
| **Integrations** | Shows installed tools, imported files, their SHA-256 hashes and the activity log. |

All workspaces are connected.

For example:
- Open a device to see its related alerts.
- Open an alert to find the device on the network map.
- Check where imported evidence came from.
- Press **Ctrl+K** to quickly find different parts of the application.

For more information, read [docs/FEATURES.md](docs/FEATURES.md) and [docs/USER_GUIDE.md](docs/USER_GUIDE.md).

## Installation

### Requirements

- Python 3.10 or newer.
- Nmap (optional, required for network scans).
- Wireshark/TShark (optional, required for packet analysis).

Download the optional tools:

- [Nmap](https://nmap.org/download)
- [Wireshark](https://www.wireshark.org/download.html)

### Setup

Create a virtual environment:

```bash
python -m venv .venv
```

Activate it on Windows:

```bash
.venv\Scripts\activate
```

On Linux or macOS:

```bash
source .venv/bin/activate
```

Install the application and development packages:

```bash
pip install -e ".[gui,dev]"
```

Check your system for required tools and permissions:

```bash
shadowcr3-na doctor
```

Start the desktop application:

```bash
shadowcr3-na-gui
```

## Command Line Usage

Shadowcr3 Network Analyzer also includes a command-line interface (CLI).

Some available commands:

**Export the network map as a PDF:**

```bash
shadowcr3-na map --pdf map.pdf
```

**Run an authorised network scan:**

```bash
shadowcr3-na scan 192.168.1.0/24 --i-am-authorised --save --pdf r.pdf
```

**View scan history:**

```bash
shadowcr3-na history
```

**View the activity log:**

```bash
shadowcr3-na audit
```

**Check system requirements:**

```bash
shadowcr3-na doctor
```

For more commands and their exit codes, see [docs/USER_GUIDE.md](docs/USER_GUIDE.md).

## Keyboard Shortcuts

| Shortcut | Action |
|---|---|
| `Ctrl+1` to `Ctrl+7` | Switch between workspaces |
| `Ctrl+K` | Find and open anything |
| `F5` | Refresh |
| `Ctrl+Q` | Quit the application |

## Code Quality and Testing

The project includes **277 automated tests** covering:

- Core application features.
- Database storage.
- File and data parsers.
- PDF report content.
- Command-line commands.
- Desktop application behaviour.

The tests run without opening an actual desktop window.

The project also uses:

- **Ruff** for code quality checks.
- **Mypy** for type checking.
- Version-controlled database migrations.
- An append-only activity log.
- Cancellable operations with time limits for external tools.

To run all checks:

```bash
python -m ruff check src tests
python -m mypy src
python -m pytest
```

## Known Limitations

- **Network Map:** Shows only part of the network. Devices that have not recently communicated with your computer may not appear.
- **Wi-Fi Information:** Network name and signal strength are collected using `netsh` on Windows or `nmcli` on Linux. macOS has not been tested.
- **Network Scanning:** Currently supports IPv4 and one target per scan. Only one scan can run at a time in each process.
- **PDF Reports:** Use standard fonts. Some special characters may appear as `?`.
- **Activity Log:** Prevents accidental changes, but a user with sufficient local permissions can still modify it.
