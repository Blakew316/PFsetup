"""T-Sky 'Mecha Fireworks' 2026 product catalogue PDF (40 pages, image-only: one 150-ppi JPEG per page).
Same layout as the Mecha section of the T-Sky 2027 TS catalogue, read with the shared code in sites/_tsky_ocr.py
(product blocks anchored on the MC#### line, ruled index tables cell by cell, QR codes with pyzbar).
The numerical / alphabetical index (pdf pp. 36-37) is the master list. Its 'Bar Code' column is NOT reliable in
this edition: most cells repeat T-Sky barcodes of other items (MC0520 is printed with 841527100015, the barcode of
T-Sky TS0001). T-Sky/Mecha barcodes carry the item number (digits 8-11), so a barcode whose number is not the
item's (or a near colour variant of it) is not kept in upcs but in upcs_other_item.
Category: contents range of the printed page (contents page, read by eye), else the heading above the item.
brand Mecha Fireworks. No prices in the catalogue. OCR results cached in <webcrawl>/cache/ocr-mecha-2026.json."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d
import _tsky_ocr as t

URL = "https://www.t-skyfireworks.com/wp-content/uploads/2025/07/2026-Mecha-Product-Catalog.pdf"
STORE = "t-skyfireworks-com-2026-mecha-catalog-pdf"
RANGES = [(17, 19, "Rack (Assortment)"), (19, 22, "500 Gram Cake"), (22, 22, "200 Gram Cake"),
          (23, 23, "500 Gram Fountain"), (23, 26, "200 Gram Fountain"), (27, 27, "Artillery Shell"),
          (27, 28, "Roman Candle"), (28, 29, "Handhold Fountain"), (29, 29, "Rocket"), (29, 29, "Spinner")]

pdf = d.download(URL, "mecha-2026-catalog.pdf")
pages, index = t.run(pdf, r"M[CG0O]|C", workers=3, cache=str(d.WORK / "cache" / "ocr-mecha-2026.json"))
rows = t.build_rows(pages, index, STORE, URL, brand_of=lambda c: "Mecha Fireworks", ranges=RANGES,
                    section_of=lambda c, p: "2026 New Product" if p and 1 <= p <= 16 else "",
                    price_note="no price in the Mecha 2026 catalogue")
d.write("mecha-2026", rows)
