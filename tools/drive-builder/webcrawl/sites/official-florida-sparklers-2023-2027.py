"""Florida Division of State Fire Marshal: approved sparkler lists (fountains, novelties and other non-aerial items
Florida calls "sparklers", s. 791.013(1) F.S.) for 2026-27, 2025-26 and 2023-24, published as PDFs on
myfloridacfo.com. Columns: Name | Brand | Description | Manufacturer (pdftotext -layout, split on 2+ spaces).
There is no item-number column; an item number is taken only when it is printed in the listed name with a letter
prefix (e.g. 'YELLOW STARS CP1062', 'TYPHOON / CP349', 'CURSE OF THE MUMMY ITEM #GG0259', 'FLASHING SIGNAL BC-213').
The Manufacturer column is garbled in the source (first word + 'FIREWORKS', e.g. 'GREAT FIREWORKS'), so it is kept
only as manufacturer_listed. One output per list: out/official-florida-sparklers-<period>.jsonl. No prices."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re, json; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d
from pf_builder.sources import BRAND_WORDS

BASE = "https://myfloridacfo.com/docs-sf/state-fire-marshal-libraries/sfm-documents/bfp/approved-sparklers-list/"
DOCS = [("2026-27", "2026-02-01 to 2027-01-31", BASE + "2026-2027-approved-sparkler-list.pdf?sfvrsn=ddae56e1_1", "fl-sparklers-2026-27.pdf"),
        ("2025-26", "2025-02-01 to 2026-01-31", BASE + "2025-2026-approved-sparklers-list.pdf?sfvrsn=d2dc3bba_1", "fl-sparklers-2025-26.pdf"),
        ("2023-24", "2023-02-01 to 2024-01-31",
         "https://www.myfloridacfo.com/docs-sf/state-fire-marshal-libraries/sfm-documents/bfp/approved-sparklers-list/2023-2024-approved-sparklers-list.pdf",
         "fl-sparklers-2023-24.pdf")]
# brands as listed -> full brand name, only where certain
BRANDS = dict(BRAND_WORDS)
BRANDS.update({"tnt": "TNT Fireworks", "tnt fireworks": "TNT Fireworks", "black cat": "Black Cat Fireworks",
               "foa": "Fireworks Over America", "great grizzly": "Great Grizzly", "bald eagle": "Bald Eagle",
               "brothers": "Brothers Pyrotechnics", "red lantern": "Red Lantern", "blackcat": "Black Cat Fireworks",
               "phantom": "Phantom Fireworks", "phantom fireworks": "Phantom Fireworks", "jakes fireworks": "Jake's Fireworks",
               "jake's fireworks": "Jake's Fireworks", "show time": "Showtime Fireworks", "showtime": "Showtime Fireworks",
               "winda": "Winda Fireworks", "world class": "World Class Fireworks"})
# item number printed in the name: letter prefix + digits; optional 'ITEM #', 'NO:', '/' before it
CODE = re.compile(r"(?:^|[\s/,(]+)(?:ITEM\s*#\s*|NO\.?:?\s*|#\s*)?(?<![A-Z0-9])([A-Z]{1,4}(?:[-#][A-Z]?|\s?)\d{2,5}[A-Z]?(?:-\d{1,4}[A-Z]?)?)(?![A-Z0-9\x22\x27”″])")
NOT_CODE = re.compile(r"^(?:NO|NUMBER|X|M|MM|IN|PK|PC|SIZE|ITEM)[\s\-#]?\d")


def title(s):
    s = s.replace("’", "'")
    if not s.isupper(): return s
    s = re.sub(r"[A-Za-z]+('[A-Za-z]+)?", lambda m: m.group(0).capitalize(), s.lower())
    return re.sub(r"\b(Tnt|Usa|Ii|Iii|Iv|Foa|Bj|Led)\b", lambda m: m.group(0).upper(), s)


def code_of(name):
    for m in CODE.finditer(name.upper()):
        c = m.group(1)
        if NOT_CODE.match(c) or not re.search(r"\d", c): continue
        return c.replace("#", "").replace(" ", ""), m
    return "", None


for period, dates, url, fn in DOCS:
    store = f"official-florida-sparklers-{period}"
    text = d.pdftext(d.download(url, fn))
    rows, seen = [], set()
    for ln in text.split("\n"):
        p = [x.strip() for x in re.split(r"\s{2,}", ln.strip()) if x.strip()]
        if len(p) == 4: name, brand, desc, mfr = p
        elif len(p) == 3: name, brand, mfr = p; desc = ""     # 'NITRO FLASH NV38  EASY-LITE  EASY FIREWORKS' (no description)
        else: continue
        if name == "Name" and brand == "Brand": continue
        key = (name.upper(), brand.upper(), desc.upper())
        if key in seen: continue
        seen.add(key)
        sku, m = code_of(name)
        clean = name
        if m: clean = (name[:m.start()] + name[m.end():]).strip(" /-,") or sku   # a bare code ('HN60') stays the name
        b = BRANDS.get(brand.lower().strip(), "")
        rows.append(d.row(store, url, name=re.sub(r"\s+", " ", clean if clean == sku else title(clean)), brand=b or title(brand), sku=sku,
                          brand_listed=brand, listed_name=name, manufacturer_listed=mfr, description=desc,
                          category=f"Florida approved sparkler list {dates}", fireworks_class="florida-approved-sparkler",
                          case_price="", unit_price="", pack="", price_note="no price (state approval list)"))
    out = d.WORK / "out" / f"{store}.jsonl"
    with open(out, "w") as f:
        for r in rows: f.write(json.dumps(r) + "\n")
    print(store, len(rows), "rows; sku", sum(1 for r in rows if r["sku"]))
