"""Wild Willy's / Flashing Fireworks 2024 wholesale catalogue (Shopify CDN PDF): item number + name + section.
Shots/packing are laid out in free-floating columns that pdftotext can't attribute reliably (checked against
flashingfireworks.com: ~20% mismatches), so they are left out; the website rows carry them."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d
URL = "https://cdn.shopify.com/s/files/1/0462/0458/4086/files/WWF-2024-WEB.pdf"
ITEM = re.compile(r"\b((?:FF|SP|FB)\d{3,5}[A-Z]?)\s*(?:[-–‘'’]\s*)?([^\s].*?)?(?=\s{3,}|$)")
CATS = ["NEW ITEMS", "ARTILLERY", "SHOOTER", "MULTI-CAKE", "FAN CAKE", "3 INCH", "500 GRAM", "200 GRAM", "SMALL CAKE",
        "FOUNTAIN", "STROBE", "FIRECRACKER", "MISSILE", "PARACHUTE", "ROMAN CANDLE", "SPINNER", "FLYER", "SPARKLER",
        "NOVELT", "SMOKE", "SNAKE", "STICK ROCKET", "ASSORTMENT", "FIRING", "TENT"]
text = d.pdftext(d.download(URL, "wwf-2024.pdf"))
rows, seen = [], set()
for page in text.split("\f"):
    up = page.upper()
    cat = next((c for c in CATS if c in up), "")
    for m, block in d.column_blocks(page, ITEM):
        sku, name = m.group(1), (m.group(2) or "").strip(" -–")
        if not name and block: name = block[0]
        name = re.sub(r"^[‘'’]|[‘'’]$", "", name).strip()
        if sku in seen: continue
        seen.add(sku)
        rows.append(d.row("wwf-2024-catalog-pdf", URL, name=name, brand="Flashing Fireworks", sku=sku, category=cat.title()))
d.write("wwf-2024", rows)
