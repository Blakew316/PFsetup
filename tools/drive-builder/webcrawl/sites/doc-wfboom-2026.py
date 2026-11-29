"""wfboom.com (Hubbard, Ohio) 2026 price lists: 1.4G fall wholesale list (case pack, CASE price, brand, status)
and the 2026 retail list (unit price). Item numbers are the store's own '#01001' codes."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d
WURL = "https://wfboom.com/wp-content/uploads/2026PriceList.pdf"
RURL = "https://wfboom.com/wp-content/uploads/2026RetailPriceList.pdf"
WROW = re.compile(r"^\s*(\S.*?)\s+(?:(OS)\s+)?#(\d{5})\s+(In Stock|TBD|Out of Stock|Sold Out|[A-Za-z][A-Za-z ]*?)?\s*\$\s*([\d,]+\.\d\d)\s+(.*?)(?:\s{3,}(\S.*?))?\s*$")
RROW = re.compile(r"^\s*(\S.*?)\s+#(\d{5})\s+(?:(\S+)\s+)?\$\s*([\d,]+\.\d\d)\s*(.*?)(?:\s{3,}(\S.*?))?\s*$")
CAT = re.compile(r"^\s*([A-Z][A-Z0-9 &'/.,()\-]+?)\s{3,}ITEM\b")
def clean_pack(name):
    m = re.search(r"\s(\d+(?:/[\d,]+)+)$", name)
    return (name[:m.start()].strip(), m.group(1)) if m else (name.strip(), "")
rows, cat = [], ""
for ln in d.pdftext(d.download(WURL, "wfboom-2026-wholesale.pdf")).split("\n"):
    c = CAT.match(ln)
    if c: cat = c.group(1).strip(); continue
    m = WROW.match(ln)
    if not m: continue
    name, os_, item, status, price, desc, brand = m.groups()
    name, pack = clean_pack(name)
    shots = re.search(r"(\d+)\s*SHOTS?\b", name + " " + desc, re.I)
    rows.append(d.row("wfboom.com-2026-wholesale-pricelist", WURL, name=name, brand=(brand or "").strip(), sku="#" + item,
                      price=price.replace(",", ""), category=cat.title(), description=desc.strip()[:600], pack=pack,
                      shots=shots.group(1) if shots else "", stock_note=(status or "").strip(),
                      price_note="wholesale CASE price (2026 1.4G fall price list, updated 11-16-26)"))
d.write("wfboom-2026-wholesale", rows)
rows, cat = [], ""
for ln in d.pdftext(d.download(RURL, "wfboom-2026-retail.pdf")).split("\n"):
    c = CAT.match(ln)
    if c: cat = c.group(1).strip(); continue
    m = RROW.match(ln)
    if not m: continue
    name, item, qty, price, desc, unit = m.groups()
    rows.append(d.row("wfboom.com-2026-retail-pricelist", RURL, name=name.strip(), sku="#" + item, price=price.replace(",", ""),
                      category=cat.title(), description=desc.strip()[:600], unit=(unit or "").strip(),
                      price_note="retail price per unit shown in the list (2026 retail price list)"))
d.write("wfboom-2026-retail", rows)
