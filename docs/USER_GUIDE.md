# User guide

## Start
`shadowcr3-na doctor` first: it checks Nmap, TShark, privileges and the history database.
Then `shadowcr3-na-gui`. The first screen reads your router, devices and Wi-Fi without sending anything.

## Core workflows
1. **See my network**: open Network Map. Devices appear around the router; press Refresh to re-read.
   Faded dots were not seen recently; a green ring marks a new device.
2. **Find out more about one device**: click it. The card shows facts and where each came from.
   Use *Scan* (pre-fills Reconnaissance, you still tick authorisation), *Alerts*, *Assets* or *Investigate*.
3. **Triage alerts**: Alerts, Import Suricata EVE JSON, select a row, acknowledge, resolve or mark as false
   positive, add notes, *Show on map*.
4. **Inspect a capture**: Packets, open a PCAP/PCAPNG, filter, *Add conversations to the map*.
5. **Write it up**: Investigations, create a case, add evidence from any page, write notes, export a PDF.
6. **Jump anywhere**: `Ctrl+K`, type a device name, IP, alert signature, case title or action.

## Navigation targets
The same strings drive buttons, toasts and the palette:

| Target | Opens |
|---|---|
| `map:<ip>` | Network Map with that device selected and pinged |
| `assets:<ip>` | Assets with the device selected |
| `alerts:<ip>` / `alerts:` | Alerts filtered by address / unfiltered |
| `alert:<id>` | Alerts with that alert selected |
| `investigation:<id>` | Investigations with that case open |
| `recon:<target>\|<profile>` | Reconnaissance pre-filled, never pre-authorised |
| `page:<0-6>` | A workspace by position |

## CLI
```
shadowcr3-na map [--pdf FILE]
shadowcr3-na scan TARGET [--profile discovery|quick-ports|services] --i-am-authorised
                         [--confirm-high-impact] [--save] [--pdf FILE | --csv FILE]
shadowcr3-na history list|show|export|delete|prune
shadowcr3-na audit | doctor
```
Exit codes: 0 ok, 2 invalid input or missing authorisation, 3 out of scope, 4 tool missing, 5 timeout,
6 failure, 7 high-impact not confirmed, 8 rate limited, 9 storage or audit unavailable, 130 interrupted.

## Where data lives
`%LOCALAPPDATA%\shadowcr3-na\` (Windows) or `~/.local/share/shadowcr3-na/`; override with `SHADOWCR3_NA_HOME`.
Demo mode uses memory only.
