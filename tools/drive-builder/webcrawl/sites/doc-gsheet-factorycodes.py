"""Public Google Sheet: consumer fireworks by factory code (brand, product ID, name with year). Item numbers only."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d, openpyxl
URL = "https://docs.google.com/spreadsheets/d/1Kw6fnCgxLVsHf-IGvYpiuQPNc5yHDj4zwx2j7PmECts/export?format=xlsx"
wb = openpyxl.load_workbook(d.download(URL, "gsheet-1Kw6.xlsx"), read_only=True, data_only=True)
rows, seen = [], set()
ws = wb["By Brand"]
hdr = None
for r in ws.iter_rows(values_only=True):
    vals = list(r)
    if hdr is None:
        if "Product Brand" in vals: hdr = {str(v): i for i, v in enumerate(vals) if v}
        continue
    g = lambda k: vals[hdr[k]] if hdr.get(k) is not None and hdr[k] < len(vals) else None
    brand, name, pid = g("Product Brand"), g("Product Name"), g("Product ID")
    if not name: continue
    name = str(name).strip(); year = re.search(r"\(([\d/?]{4,})\)\s*$", name)
    key = (brand, name, pid)
    if key in seen: continue
    seen.add(key)
    rows.append(d.row("docs.google.com-1Kw6-factory-codes", URL.replace("/export?format=xlsx", "/edit"),
                      name=re.sub(r"\s*\([\d/?]{4,}\)\s*$", "", name), brand=str(brand or "").strip(), sku=str(pid or "").strip(),
                      category="", year=year.group(1) if year else "", factory_code=str(g("Factory Code") or "")))
d.write("gsheet-factorycodes", rows)
