"""Pyroland Fireworks wholesale 2024 order sheet (posted on talk.fireants.org): brand, item, case pack,
#1/#2/PyroMVP CASE prices. No item numbers or barcodes."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d
URL = "https://talk.fireants.org/uploads/short-url/tCdefCACj3X1QyYb9kfyeVlzETB.pdf"
ROW = re.compile(r"^\s*(\S.*?)\s{2,}(\S.*?)\s{2,}(\d+\s*/\s*\d+(?:\s*/\s*\d+)?)\s+\$([\d,]+\.\d\d)\s+\$([\d,]+\.\d\d)\s+\$([\d,]+\.\d\d)")
rows, cat = [], ""
for ln in d.pdftext(d.download(URL, "fireants-pyroland.pdf")).split("\n"):
    m = ROW.match(ln)
    if not m:
        s = ln.strip()
        if s and "$" not in s and len(s) < 40 and not s.startswith("Brand"): cat = s
        continue
    brand, name, case, p1, p2, p3 = m.groups()
    rows.append(d.row("pyroland-wholesale-2024-pdf", URL, name=name.strip(), brand=brand.strip(), price=p1.replace(",", ""),
                      category=cat, pack=case.replace(" ", ""), tiers=[p1, p2, p3],
                      price_note="wholesale CASE price (#1 tier; #2 and PyroMVP in tiers)"))
d.write("pyroland-2024", rows)
