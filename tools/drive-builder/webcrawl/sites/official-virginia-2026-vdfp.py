"""Virginia State Fire Marshal (vdfp.virginia.gov): 2026 Approved Permissible Fireworks (text PDF, 51 pages).
Layout: DISTRIBUTOR | ITEM # | PRODUCT NAME (pdftotext -layout, split on 2+ spaces), grouped by distributor.
brand: the distributor when it is a maker/importer with its own line (TNT, Phantom, Fireworks Over America, Jake's,
NCI/Great Grizzly, Winco, Gorilla) -- except when the item number carries another maker's well-known prefix (KM =
World Class, CE = Cutting Edge, BP = Brothers, BC = Black Cat, GG = Great Grizzly, MX = Mighty Max) or the name
names a brand in brackets; for retail distributors (Fireworks Now, Herbie's, Garrett's, Keystone) only those
prefix/name brands are used. sku: the listed item # for maker/importer distributors and for maker-prefixed codes;
a retailer's own number (Keystone K..., Garrett's GPF...) goes to dealer_item. The distributor is kept in
"distributor", the item # as printed in "item_listed". No prices."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re, json; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d
from pf_builder.sources import BRAND_WORDS

URL = "https://www.vdfp.virginia.gov/media/vdfp/site-content/documents/documents-for-permits-section/Virginia-2026-Approved-Permissible-Fireworks-final.pdf"
STORE = "official-virginia-2026-vdfp"
MAKERS = {"TNT": "TNT Fireworks", "Phantom": "Phantom Fireworks", "Fireworks Over America": "Fireworks Over America",
          "Jake's": "Jake's Fireworks", "NCI/Great Grizzly": "Great Grizzly", "Winco": "Winco Fireworks",
          "Gorilla": "Gorilla Fireworks"}
PREFIX = [(re.compile(r"^KM[\s-]?\d"), "World Class Fireworks"), (re.compile(r"^CE[\s-]?\d"), "Cutting Edge Fireworks"),
          (re.compile(r"^BP[\s-]?[A-Z]?\d"), "Brothers Pyrotechnics"), (re.compile(r"^BC[\s-]?\d"), "Black Cat Fireworks"),
          (re.compile(r"^GG[\s-]?\d"), "Great Grizzly"), (re.compile(r"^MX[\s-]?\d"), "Mighty Max"),
          (re.compile(r"^FOA[\s-]?\d"), "Fireworks Over America")]
NAME_BRANDS = dict(BRAND_WORDS, **{"mighty max": "Mighty Max", "gorilla": "Gorilla Fireworks", "gorilla brand": "Gorilla Fireworks"})
PAREN = re.compile(r"\(\s*([^)]*?)\s*\)|\s+-\s+([A-Z ]+?)\s+BRAND\s*$")


def title(s):
    if s.isupper():
        s = re.sub(r"[A-Za-z]+('[A-Za-z]+)?", lambda m: m.group(0).capitalize(), s.lower())
        s = re.sub(r"\b(Tnt|Usa|Ii|Iii|Rwb|Xl)\b", lambda m: m.group(0).upper(), s)
    return s


text = d.pdftext(d.download(URL, "va-2026-vdfp.pdf"))
rows, seen = [], set()
for line in text.splitlines():
    parts = [p.strip() for p in re.split(r"\s{2,}", line.strip()) if p.strip()]
    if len(parts) != 3 or parts[0].upper() == "DISTRIBUTOR": continue
    dist, item, name = parts
    if not re.search(r"\d", item) or len(item) > 24: continue
    name = re.sub(r"\s+", " ", name).strip(" -")
    key = (dist, item.upper(), name.lower())
    if key in seen: continue                 # the list repeats some lines verbatim
    seen.add(key)
    brand, src = "", ""
    for m in PAREN.finditer(name):
        inner = (m.group(1) or m.group(2) or "").strip().lower()
        if inner in NAME_BRANDS:
            brand, src = NAME_BRANDS[inner], "name"
            name = (name[:m.start()] + name[m.end():]).strip(" -"); break
    pref = next((b for p, b in PREFIX if p.match(item.upper())), "")
    if not brand and pref: brand, src = pref, "item-prefix"
    if not brand and dist in MAKERS: brand, src = MAKERS[dist], "distributor"
    maker_item = dist in MAKERS or bool(pref)
    extra = {} if maker_item else {"dealer_item": item}
    rows.append(d.row(STORE, URL, name=title(name), brand=brand, sku=item if maker_item else "", item_listed=item,
                      distributor=dist, brand_source=src, category="Virginia 2026 approved permissible fireworks",
                      case_price="", unit_price="", pack="", price_note="no price (state approval list)", **extra))
with open(d.WORK / "out" / f"{STORE}.jsonl", "w") as f:
    for r in rows: f.write(json.dumps(r) + "\n")
print(STORE, len(rows), "rows; sku", sum(1 for r in rows if r["sku"]), "; brand", sum(1 for r in rows if r["brand"]),
      "; dealer_item", sum(1 for r in rows if r.get("dealer_item")))
