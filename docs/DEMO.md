# Demonstration

## Run it live (3 minutes)
```
pip install -e ".[gui]"
shadowcr3-na-gui --demo            # add --no-intro to skip the brand intro
```
The window title says DEMO DATA; everything is synthetic and held in memory.

| Time | Do | You should see |
|---|---|---|
| 0:00 | Watch the intro, then the map | Devices pop in from the router outward, radar sweep, data pulses on conversations |
| 0:20 | Click **nas** | Device card with provenance; *1 imported alert mentions this address* |
| 0:35 | Click **Alerts** on the card | Alerts page filtered to that address, severity pills |
| 0:50 | Click **Show on map** | Back to the map, device pinged |
| 1:05 | Wait until about 14 s after launch | Toast "New device on your network" (192.168.1.58) with a ping on the map; click it |
| 1:30 | `Ctrl+K`, type `gaming` | Palette lists the device and the investigation about it |
| 1:50 | Open the investigation | Linked alert and device, notes; *Open evidence* jumps back |
| 2:20 | Export map (PDF) | Branded report |
| 2:40 | View > Theme > Light | Same design in the light theme |

## Recorded walkthrough
![demo](demo/demo.gif)

Screenshots: [map](demo/01-network-map.png), [device card](demo/02-device-card.png),
[alerts](demo/03-alerts.png), [new device toast](demo/04-new-device-toast.png),
[palette](demo/05-command-palette.png), [investigation](demo/06-investigation.png),
[integrations](demo/07-integrations.png), [light theme](demo/08-light-theme.png),
[PDF report](demo/network-map-report.pdf).

## Re-record it
```
QT_QPA_PLATFORM=offscreen python scripts/capture_demo.py
```
It drives the real application offscreen and rewrites everything in `docs/demo/`.

## Prove it works
```
python -m ruff check src tests && python -m mypy src && python -m pytest -q
```
