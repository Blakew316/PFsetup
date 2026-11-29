"""Mess's Fireworks (fireworks1.com) 2025 + 2026 price lists: name, unit price, case count, discounted case price,
brand code and the maker's item number."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d
DOCS = [("2026", "https://fireworks1.com/uploads/file/2026%20Price%20List.pdf", "fireworks1-2026.pdf"),
        ("2025", "https://fireworks1.com/uploads/file/2025%20Price%20List.pdf", "fireworks1-2025.pdf")]
ROW = re.compile(r"^\s*(\S.*?)\s{2,}\$([\d,]+\.\d\d)\s+(\d+)\s+(No Disc\.?|\$[\d,]+\.\d\d)\s+(\S+)(?:\s+(\S+))?\s*$")
for year, url, fn in DOCS:
    rows, cat = [], ""
    for ln in d.pdftext(d.download(url, fn)).split("\n"):
        m = ROW.match(ln)
        if not m:
            s = ln.strip()
            if s and "$" not in s and len(s) < 60 and not re.search(r"(?i)subject to|price list|available|website|^name\s", s): cat = s
            continue
        name, price, cc, disc, brand, sku = m.groups(); sku = "" if not sku or sku == "N/A" else sku
        rows.append(d.row(f"fireworks1.com-pricelist-{year}", url, name=name.strip(), brand=brand, sku=sku,
                          price=price.replace(",", ""), category=cat, case_count=cc,
                          case_price=disc.replace("$", "").replace(",", "") if disc.startswith("$") else "",
                          price_note="unit retail; case_price = discounted price for a full case"))
    d.write(f"mess-fireworks-{year}", rows)
