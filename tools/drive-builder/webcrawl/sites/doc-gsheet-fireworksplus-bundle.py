"""Public Google Sheet linked from fireworksplus.com 'shop all fireworks' bundle page: contents list
('ITEM#: NAME', quantity). Item numbers and names only."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d, openpyxl
URL = "https://docs.google.com/spreadsheets/d/1OhMi9clVBkk0s6gK6rvHvvO7qp5BHKqGBKZS0LWpu3M/export?format=xlsx"
ws = openpyxl.load_workbook(d.download(URL, "gsheet-1OhMi.xlsx"), data_only=True).active
rows = []
for r in ws.iter_rows(min_row=2, values_only=True):
    t = str(r[1] or "").strip()
    m = re.match(r"([A-Z0-9][A-Z0-9\-/.]+)\s*[:·]\s*(.+)", t)
    if not m: continue
    rows.append(d.row("docs.google.com-1OhMi-fireworksplus-bundle", URL.replace("/export?format=xlsx", "/edit"), name=m.group(2).strip(),
                      sku=m.group(1), bundle_qty=str(r[2] or "")))
d.write("gsheet-fireworksplus-bundle", rows)
