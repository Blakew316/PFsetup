"""Public Google Sheet: a retail stand's 2026 price list (one tab per category: name, unit retail price, stock note).
Publisher not named in the sheet. No item numbers or barcodes."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d, openpyxl
URL = "https://docs.google.com/spreadsheets/d/1MhZ6TybhTIBWNPBOdKcgtlm-sO7cPyCk7azew7OazHQ/export?format=xlsx"
wb = openpyxl.load_workbook(d.download(URL, "gsheet-1MhZ.xlsx"), read_only=True, data_only=True)
rows, seen = [], set()
for ws in wb:
    for r in ws.iter_rows(values_only=True):
        vals = [v for v in r if v is not None]
        if len(vals) < 2 or not isinstance(vals[0], str) or vals[1] == "Price": continue
        name, price = vals[0].strip(), vals[1]
        if not isinstance(price, (int, float)): continue
        if (name, ws.title) in seen or name in {n for n, _ in seen}: continue
        seen.add((name, ws.title))
        shots = re.search(r"(\d+)\s*shots", name, re.I)
        rows.append(d.row("docs.google.com-1MhZ-retail-pricelist", URL.replace("/export?format=xlsx", "/edit"),
                          name=name, price=f"{price:.2f}", category=ws.title, shots=shots.group(1) if shots else "",
                          price_note="unit retail", stock_note=str(vals[2]).strip() if len(vals) > 2 else ""))
d.write("gsheet-retail-1MhZ", rows)
