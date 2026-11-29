"""SFX Fireworks / Great American Fireworks Co. public barcode spreadsheet (sfxfireworks.com/resources/SFXBarcodes.csv).
One row per item: retail barcodes (product package, each, pack of N, sub-packs) in upcs; shipping-carton GTIN-14s
kept apart in carton_gtins."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, csv, io; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d
URL = "https://www.sfxfireworks.com/resources/SFXBarcodes.csv"
PAGE = "https://www.sfxfireworks.com/product-barcodes"
items = {}
for r in csv.DictReader(io.StringIO(open(d.download(URL, "sfx-barcodes.csv"), encoding="utf-8-sig", errors="replace").read())):
    sku = (r.get("Item No.") or "").strip()
    if not sku: continue
    it = items.setdefault(sku, {"name": (r.get("Name") or "").strip(), "upcs": [], "carton": [], "labels": []})
    g = d.normalize_gtin(r.get("Barcode") or "")
    if not g: continue
    label = (r.get("Barcode Name") or "").strip()
    if "carton" in label.lower(): it["carton"].append(g)
    elif g not in it["upcs"]: it["upcs"].append(g); it["labels"].append(f"{g}={label}")
rows = [d.row("sfxfireworks.com-barcodes-csv", URL, name=v["name"], brand="SFX Fireworks / Great American Fireworks Co.", sku=k,
              upcs=v["upcs"], carton_gtins=v["carton"], barcode_labels="; ".join(v["labels"]), source_page=PAGE)
        for k, v in items.items()]
d.write("sfx-barcodes", rows)
