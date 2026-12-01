"""Springbrook Fireworks 2026 price list PDF (Shopify-hosted 'Price_List_2026.pdf', 15 pages):
Category | Item | Price, 'inventory and prices subject to change'. The price is the store's retail price for one
item as sold (each / pack as named). No item numbers, brands, UPCs, packs or links. Two category typos in the
list ('Nolvety', 'Sky Laterns') are corrected in category; category_raw keeps the printed text."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d

URL = "https://cdn.shopify.com/s/files/1/0025/5855/8319/files/Price_List_2026.pdf?v=1788728082"
STORE = "springbrookfireworks-2026-pricelist"
FIX = {"Nolvety": "Novelty", "Sky Laterns": "Sky Lanterns"}

rows = []
for ln in d.pdftext(d.download(URL, "springbrook-2026.pdf")).split("\n"):
    p = re.split(r"\s{2,}", ln.strip())
    if len(p) != 3 or not re.fullmatch(r"\$[\d,]+\.\d\d", p[2]): continue
    cat, name, price = p[0], p[1], p[2].lstrip("$").replace(",", "")
    shots = re.search(r"(\d+)\s*Shots?\b", name, re.I)
    grams = re.search(r"([\d,]+)\s*(?:Gram|g)\b", cat + " " + name)
    extra = {"category_raw": cat} if cat in FIX else {}
    rows.append(d.row(STORE, URL, name=name, brand="", sku="", category=FIX.get(cat, cat),
                      shots=shots.group(1) if shots else "", grams=grams.group(1).replace(",", "") if grams else "",
                      retail_price=price, unit_price=price, case_price="", price=price,
                      price_note="Springbrook Fireworks 2026 retail price for one item as sold (price list; "
                                 "inventory and prices subject to change)", **extra))
d.write("springbrook-2026", rows)
