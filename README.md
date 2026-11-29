# PF Fireworks

**by Processor Freedom** — scan a firework, watch it light up the sky.

A customer scans a product in the store and the TV plays that product's demo video.
Demos live on a USB drive plugged into a Google TV box, so playback never depends on
store Wi-Fi.

| Part | Folder | What it is |
|---|---|---|
| TV app | [`android/`](android) | Android TV / Google TV app. Reads the drive, plays the demo for each scan, shows an attract screen between scans. |
| Drive tool | [`tools/drive-builder/`](tools/drive-builder) | `pf-fireworks` command: turns a product list into a finished drive (finds videos, downloads, converts, writes the catalog), learns barcodes. |
| Website | [`web/`](web) | **https://blakew316.github.io/PFsetup/** — staff phone scanner (pairs with a TV), [/demo](https://blakew316.github.io/PFsetup/demo) (no TV needed), and [/upload](https://blakew316.github.io/PFsetup/upload) where merchants load their inventory spreadsheet, see which products have demo videos, and download ready-made download scripts. Files are read in the browser and never uploaded. |
| TV installer | [`tools/tv-install/`](tools/tv-install) | One-click scripts that install the TV app over Wi-Fi (ADB). |

## How it fits together

```
Barcode scanner (USB/Bluetooth) ─┐
                                 ├─► Google TV box + PF Fireworks app ─HDMI─► TV
USB drive: PFFireworks/          ─┘          ▲
  videos/<code>__<name>.mp4                  │ scans (realtime relay)
  catalog.json                    Staff phone ┘ (web app, camera scanning)
```

A scanned code is matched to a video by the shared rules in
[`spec/barcode-vectors.json`](spec/barcode-vectors.json) — UPC-A, EAN-13 and
GTIN-14 forms of one product match, and supplier SKUs like `BP2453` work too.

## Documents

- [Merchant guide: loading videos with yt-dlp](docs/MERCHANT_VIDEO_GUIDE.md) — hand this to merchants
- [TV setup: hardware, install, pairing](docs/TV_SETUP.md)
- [Drive format](docs/DRIVE_FORMAT.md)

## Building a drive (PF staff)

```bash
cd tools/drive-builder && pip install -e .
pf-fireworks find-videos inventory.xlsx          # finds demos, SKUs, brands → inventory-videos.csv
pf-fireworks link inventory-videos.csv           # walk the shelves: scan boxes to attach barcodes
pf-fireworks build inventory-videos.csv E:\ --store-name "Elite Fireworks"
pf-fireworks installer E:\ --apk PF-Fireworks.apk
pf-fireworks check E:\
pf-fireworks export-web                         # refresh web/products.json for the Upload page
```

## Development

```bash
cd tools/drive-builder && python -m pytest -q          # drive tool
cd android && ./gradlew :app:testDebugUnitTest          # TV app logic + screenshots
cd android && ./gradlew :app:recordRoborazziDebug       # re-render screen images → app/build/outputs/roborazzi
```

Brand colors are placeholders in two places: `android/app/src/main/java/com/processorfreedom/pffireworks/ui/theme/Tokens.kt`
(`Brand`) and `web/styles.css` (`--accent`, `--secondary`).
