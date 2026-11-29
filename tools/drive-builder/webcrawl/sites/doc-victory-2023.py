"""Victory Fireworks Inc. (Richmond Hill, Ontario) 2023 wholesale price list: Victory item #, name, case count,
suggested RETAIL price (CAD) and a one-letter code (printed, meaning not stated)."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d
URL = "https://victoryfireworks.com/downloads.html?download=1%3A2023-wholesale-price-list"
ROW = re.compile(r"(?<!\S)(\d{1,4})\s{2,}([A-Z0-9][^\s].*?)\s{2,}(\d{1,4})\s+(\d+\.\d\d)\s+([A-Z])\b")
CATS = re.compile(r"([A-Z][A-Z &,\-/]+?)\s{2,}CASE RETAIL")
rows, seen = [], set()
cat_by_col = {}
for ln in d.pdftext(d.download(URL, "victory-2023-wholesale.pdf")).split("\n"):
    for c in CATS.finditer(ln):
        cat_by_col[0 if c.start() < 60 else 1] = c.group(1).strip()
    for m in ROW.finditer(ln):
        item, name, case, price, code = m.groups()
        if item in seen: continue
        seen.add(item)
        rows.append(d.row("victoryfireworks.com-2023-wholesale-pricelist", URL, name=name.strip(), brand="Victory Fireworks", sku=item,
                          price=price, currency="CAD", category=cat_by_col.get(0 if m.start() < 60 else 1, "").title(), case_count=case,
                          code=code, price_note="suggested retail per unit (column 'RETAIL'), CAD, 2023"))
d.write("victory-2023", rows)
