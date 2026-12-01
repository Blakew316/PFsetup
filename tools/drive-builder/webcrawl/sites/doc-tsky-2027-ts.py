"""T-Sky 2027 'TS' product catalogue PDF (204 pages, image-only: one 150-ppi JPEG per page, no text layer).
Not the same file as doc-tsky-2027.py reads: this one holds the T-Sky consumer line (TS####, printed pages
1-133) and, after it, the Mecha line (MC####, printed pages 146-191), each with its own numerical and
alphabetical index. OCR and parsing are shared with doc-mecha-2026.py (sites/_tsky_ocr.py: product blocks
anchored on the item-number line, ruled index tables read cell by cell, QR codes decoded with pyzbar).
The indexes are the master list (names, printed page, barcodes with a verified check digit); product pages add
description, packing, carton size, weight, unit size, duration, category heading and the YouTube link of the QR.
brand: TS items T-Sky Fireworks, MC items Mecha Fireworks (the Mecha section of the same file).
Category: heading above the item on its page (page tab / in-page heading), else the contents range of its
printed page (contents pages of both sections, read by eye). catalog_section: '2027 New Item' / '2026 New Item'
from the same contents ranges. No prices in the catalogue. Descriptions are OCR text (recognition errors remain).
OCR results are cached in <webcrawl>/cache/ocr-tsky-2027-ts.json (delete it to re-OCR)."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d
import _tsky_ocr as t

URL = "https://www.t-skyfireworks.com/wp-content/uploads/2026/07/2027%E5%B9%B4TS-Produt-catalogs.pdf"
STORE = "t-skyfireworks-com-2027-ts-catalog-pdf"
# contents pages (pdf p.6 for T-Sky, p.153 for Mecha): printed page ranges -> category
RANGES = [(34, 38, "Rack Assortment"), (39, 42, "Rack"), (43, 45, "500 Gram Cake Assortment"),
          (46, 46, "500 Gram Girandolas"), (47, 53, "500 Gram Cake"), (54, 78, "500 Gram Cake"),
          (79, 81, "200 Gram Cake Assortment"), (82, 89, "200 Gram Cake"), (90, 97, "Artillery Shell"),
          (98, 102, "Roman Candle"), (102, 102, "Aerial Tube"), (103, 103, "Missile"), (103, 103, "Rocket"),
          (104, 107, "Assortment"), (108, 110, "500 Gram Fountain"), (111, 117, "200 Gram Fountain"),
          (118, 118, "Handhold Fountain"), (119, 121, "Specialty"), (122, 123, "Helicopter"), (123, 123, "Spinner"),
          (124, 124, "Sparkler"), (125, 126, "Firecracker"), (126, 126, "Adult Snap"), (128, 131, "Daytime"),
          (132, 132, "Sky Lantern"),
          (179, 181, "Rack (Assortment)"), (181, 183, "500 Gram Cake"), (184, 184, "200 Gram Cake"),
          (184, 184, "500 Gram Fountain"), (185, 188, "200 Gram Fountain"), (189, 189, "Artillery Shell"),
          (189, 190, "Roman Candle"), (191, 191, "Handhold Fountain"), (191, 191, "Rocket")]


def section(code, page):
    if page is None: return ""
    if 1 <= page <= 14 or 148 <= page <= 161: return "2027 New Item"
    if 15 <= page <= 33 or 162 <= page <= 178: return "2026 New Item"
    return ""


pdf = d.download(URL, "tsky-2027-ts-catalog.pdf")
pages, index = t.run(pdf, r"T[S5$]{1,2}|M[CG0O]|C", workers=3, cache=str(d.WORK / "cache" / "ocr-tsky-2027-ts.json"))
rows = t.build_rows(pages, index, STORE, URL,
                    brand_of=lambda c: "Mecha Fireworks" if c.startswith("MC") else "T-Sky Fireworks",
                    ranges=RANGES, section_of=section, price_note="no price in the T-Sky 2027 TS catalogue")
d.write("tsky-2027-ts", rows)
