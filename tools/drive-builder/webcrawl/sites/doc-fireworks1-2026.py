"""Mess's Fireworks (fireworks1.com, Great Bend PA) 2026 price list PDF: name, unit retail price, case count, discounted
case price ("Case Prices are 20% off Retail", 'No Disc.' = no case discount), brand code and the maker's item number.
Accessories at the end (fuse, punks, racks...) carry only a unit price."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d
URL = "https://fireworks1.com/uploads/file/2026%20Price%20List.pdf"
STORE = "fireworks1-com-2026-pricelist"
# only codes whose maker is certain from the item numbers / common usage; the rest stay in brand_code
BRANDS = {"TG": "Top Gun", "WIN": "Winda", "WC": "World Class", "CE": "Cutting Edge", "BP": "Brothers", "BR": "Brothers",
          "BC": "Black Cat", "FOA": "Fireworks Over America"}
ROW = re.compile(r"^\s*(\S.*?)\s{2,}\$([\d,]+\.\d\d)\s+(\d+|--)\s+(No Disc\.?|\$[\d,]+\.\d\d|--)\s+(\S+)(?:\s+(\S+))?\s*$")
BARE = re.compile(r"^\s*(\S.*?)\s{2,}\$([\d,]+\.\d\d)\s*$")              # accessories: name + unit price only
ORPHAN = re.compile(r"^\s{40,}([A-Z0-9][A-Z0-9\-]{2,})\s*$")             # item number wrapped onto its own line
SKIP = re.compile(r"(?i)subject to|price list|available|website|wholesale|main st|^\s*name\s|^\s*case price|^\s*discounted|^\s*\d{3}-\d{3}-\d{4}")
text = d.pdftext(d.download(URL, "fireworks1-2026.pdf"))
rows, cat, seen = [], "", set()
for ln in text.split("\n"):
    m = ROW.match(ln); b = None if m else BARE.match(ln)
    if not m and not b:
        o = ORPHAN.match(ln)
        if o and rows and not rows[-1]["sku"] and rows[-1].get("brand_code"):
            rows[-1]["sku"] = o.group(1); continue
        s = ln.strip()
        if s and "$" not in s and len(s) < 60 and not SKIP.search(s) and not ORPHAN.match(ln): cat = s
        continue
    if m:
        name, price, cc, disc, code, item = m.groups()
    else:
        (name, price), cc, disc, code, item = b.groups(), "", "", "", ""
    item = "" if not item or item in ("N/A",) or set(item) <= {"-"} else item
    code = "" if not code or set(code) <= {"-"} else code
    cc = "" if not cc or cc in ("--", "0") else cc
    unit = price.replace(",", "")
    case = disc.replace("$", "").replace(",", "") if disc.startswith("$") else ""
    key = (name.strip().lower(), item, unit, cc)
    if key in seen: continue
    seen.add(key)
    extra = {"brand_code": code} if code else {}
    shots = None if re.search(r"(?i)\brack\b", name) else re.search(r"(\d+)\s*Shots?\b", name, re.I)
    tier = "case price = 20% off retail for a full case" if case else ("no case discount ('No Disc.')" if disc.startswith("No") else "")
    rows.append(d.row(STORE, URL, name=name.strip(), brand=BRANDS.get(code, ""), sku=item, category=cat,
                      shots=shots.group(1) if shots else "", pack=cc, case_count=cc,
                      case_price=case, unit_price=unit, price=case or unit, price_tier=tier,
                      price_note=("discounted CASE price (case of %s), Mess's Fireworks 2026 retail price list; unit_price = retail each" % cc) if case
                      else "unit RETAIL price, Mess's Fireworks 2026 retail price list (no wholesale offered)", **extra))
d.write("fireworks1-2026", rows)
