"""wfboom.com (Wholesale Fireworks, Hubbard, Ohio) 2026 Safe & Sane fall price list (updated 11-16-26) and 2026
Novelty price list (updated 9-21-26). Same layout as the 1.4G list read by doc-wfboom-2026.py:
NAME + case pack ('20/12/6') | OS (overstock) | #ITEM | STATUS | $ CASE price | description | brand.
Prices are wholesale list CASE prices, F.O.B. Hubbard OH, before the early-bird / quantity discount programs
(overstock 'OS' items are already discounted 42%). The '#08007' numbers are Wholesale Fireworks' own item numbers
(dealer_item; sku left empty). Brand column: Shogun, AFW (Wholesale Fireworks' own flagship brand), Raccoon; the
'WFC' code is not spelled out in the list and stays in brand_code. No links in either PDF (videos are on the site)."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d

DOCS = [("https://wfboom.com/wp-content/uploads/2026SSPriceList.pdf", "wfboom-2026-ss.pdf",
         "wfboom.com-2026-safe-and-sane-pricelist", "2026 Safe & Sane fall price list, updated 11-16-26"),
        ("https://wfboom.com/wp-content/uploads/2026NoveltyPriceList.pdf", "wfboom-2026-novelty.pdf",
         "wfboom.com-2026-novelty-pricelist", "2026 Novelty price list, updated 9-21-26")]
ROW = re.compile(r"^\s*(\S.*?)\s+(?:(OS)\s+)?#(\d{5})\s+(In Stock|TBD|Out of Stock|Sold Out|[A-Za-z][A-Za-z ]*?)?\s*"
                 r"\$\s*([\d,]+\.\d\d)\s+(.*?)(?:\s{3,}(\S.*?))?\s*$")
CAT = re.compile(r"^\s*([A-Z][A-Z0-9 &'/.,()\-]+?)\s{3,}ITEM\b")
BRANDS = {"SHOGUN": "Shogun", "AFW": "AFW", "RACCOON": "Raccoon"}


def split_pack(name):
    m = re.search(r"\s(\d+(?:/\d+)+)(?=\s*(?:\(.*\))?$)", name)
    if not m: return name.strip(), ""
    return (name[:m.start()] + name[m.end():]).strip(), m.group(1)


rows = []
for url, fn, store, label in DOCS:
    cat = ""
    for ln in d.pdftext(d.download(url, fn)).split("\n"):
        c = CAT.match(ln)
        if c: cat = c.group(1).strip(); continue
        m = ROW.match(ln)
        if not m: continue
        raw, os_, item, status, price, desc, braw = m.groups()
        name, pack = split_pack(raw)
        braw = (braw or "").strip()
        brand = BRANDS.get(braw.upper(), "")
        extra = {} if brand else ({"brand_code": braw} if braw else {})
        desc = desc.strip()
        shots = re.search(r"(\d+)\s*SHOTS?\b", raw + " " + desc, re.I)
        dur = re.search(r"(?i)lasts? (?:about |over )?((?:\d+ minutes?)?(?: ?\d+ seconds?)?)", desc)
        grams = re.search(r"\((\d+) GRAM\)", raw)
        price = price.replace(",", "")
        rows.append(d.row(store, url, name=name, name_raw=raw.strip(), brand=brand, sku="", dealer_item="#" + item,
                          category=cat.title(), description=desc[:600], pack=pack,
                          shots=shots.group(1) if shots else "", duration=dur.group(1).strip() if dur and dur.group(1).strip() else "",
                          grams=grams.group(1) if grams else "", stock_note=(status or "").strip(),
                          overstock=bool(os_), case_price=price if pack else "", unit_price="" if pack else price, price=price,
                          price_note=(f"Wholesale Fireworks wholesale list CASE price (case pack {pack}), " if pack else
                                      "Wholesale Fireworks wholesale list price EACH (no case pack; banner), ") + f"{label}; "
                                     "F.O.B. Hubbard OH, before early-bird/quantity discounts"
                                     + ("; overstock item, already discounted 42%" if os_ else ""), **extra))
d.write("wfboom-2026-ss-novelty", rows)
