"""Load staged crawl rows and drop what isn't one product's own page."""
import os, collections, glob, json, re

def load(folder=None):
    folder = folder or os.path.join(os.environ.get("PF_CRAWL_DIR", os.path.expanduser("~/.cache/pf-crawl")), "out")
    rows = []
    for f in sorted(glob.glob(os.path.join(folder, "*.jsonl"))):
        for line in open(f):
            try: rows.append(json.loads(line))
            except Exception: pass
    return clean(rows)

# Sites with "fireworks" in the name that sell something else (an Italian hardware shop)
NOT_FIREWORKS_STORES = {"diablofireworks.com", "rocky-roads-housing-foundation-inc.square.site"}

# A query string that names one product is a product page: ?products_id= (osCommerce, Zen Cart), Product_Code=
# (Miva), ?ID= (a state rule's notice file), ?list_57/633.html.
PRODUCT_QUERY = re.compile(r"(?i)[?&](variant|id|product_?id|products_id|product_code|p|pid)=|\?list_\d+/\d+\.html")
# The lines of one document (a Google Sheets export, a price-list download) all carry the document's address.
DOCUMENT_ROWS = 5

def _listing_page(r, rows_with_url):
    """A row read from a filtered listing URL (?page=4, ?sort=price) rather than from a product or a document."""
    url = r.get("url", "")
    if "?" not in url or PRODUCT_QUERY.search(url):
        return False
    return rows_with_url < DOCUMENT_ROWS or bool(re.search(r"(?i)youtube\.com|youtu\.be", url))

def clean(rows):
    import sys as _s; _s.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))
    from pf_builder.sources import normalize_gtin
    rows = [r for r in rows if r.get("name") and len(r["name"]) < 160 and r.get("store") not in NOT_FIREWORKS_STORES]
    # professional display (1.3G) and European items are not US consumer products
    rows = [r for r in rows if not (r.get("section") and r["section"] != "Consumer Fireworks")
            and not re.match(r"(?i)1\.3|F[234]|T[12]|P[12]", str(r.get("class") or ""))
            and not re.search(r"(?i)\b1\.3G\b|professional display|class b display", r["name"])]
    # brand, category and search pages that look like a product page
    rows = [r for r in rows if not re.search(r"(?i)/(brands?|categor(y|ies)|collections|search|tags?)/[^/]+/?$", r.get("url", ""))]
    for r in rows:
        # stores often put the UPC in the SKU field
        code = normalize_gtin(re.sub(r"\s", "", r.get("sku") or ""))
        if code and len(re.sub(r"\D", "", r["sku"])) >= 12 and code not in (r.get("upcs") or []):
            r["upcs"] = (r.get("upcs") or []) + [code]
    # listing pages: a filtered URL, or one page title shared by several URLs of the same store
    shared = collections.Counter((r["store"], r.get("url", "")) for r in rows)
    rows = [r for r in rows if not _listing_page(r, shared[(r["store"], r.get("url", ""))])]
    per = collections.Counter((r["store"], r["name"].strip().lower()) for r in rows)
    rows = [r for r in rows if per[(r["store"], r["name"].strip().lower())] <= 2]
    # one product seen twice in the same store (two URLs): keep the fuller row
    best = {}
    for r in rows:
        k = (r["store"], r["name"].strip().lower(), tuple(r.get("upcs") or []), r.get("sku") or "")
        if k not in best or len(json.dumps(r)) > len(json.dumps(best[k])): best[k] = r
    return list(best.values())

import sys as _sys
_sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))
from pf_builder.sources import canonical_brand as _canon

ALIASES = {"phantomfireworks": "Phantom Fireworks", "phantom": "Phantom Fireworks", "boomwow": "Boom Wow Fireworks",
           "boom wow": "Boom Wow Fireworks", "monkey mania": "Monkey Mania Fireworks", "big fireworks": "Big Fireworks",
           "five star fireworks llc": "Five Star Fireworks", "t-sky fireworks": "T-Sky Fireworks", "t-sky": "T-Sky Fireworks",
           "tsky": "T-Sky Fireworks", "brothers": "Brothers Pyrotechnics", "brothers pyrotechnics inc.": "Brothers Pyrotechnics",
           "raccoon": "Raccoon Fireworks", "winda": "Winda Fireworks", "black cat": "Black Cat Fireworks", "dominator": "Dominator Fireworks",
           "top gun": "Top Gun Fireworks", "topgun": "Top Gun Fireworks", "hopkee": "Hop Kee", "hop kee": "Hop Kee",
           "world class": "World Class Fireworks", "cutting edge": "Cutting Edge Fireworks", "sky bacon": "Sky Bacon Fireworks",
           "mad ox": "Mad Ox Fireworks", "legend": "Legend Fireworks", "fox": "Fox Fireworks", "skysong": "Skysong Fireworks",
           "bright star": "Bright Star Fireworks", "fire hawk": "Firehawk Fireworks", "firehawk": "Firehawk Fireworks",
           "happy family": "Happy Family Fireworks", "pyro demon": "Pyro Demon Fireworks", "miracle": "Miracle Fireworks",
           "space ranger": "Space Ranger Fireworks", "boomer": "Boomer Fireworks", "red apple®": "Red Apple Fireworks",
           "red apple": "Red Apple Fireworks", "red apple® fireworks": "Red Apple Fireworks", "shogun": "Shogun Fireworks",
           "megabanger": "Megabanger", "great grizzly": "Great Grizzly Fireworks", "royal pyrotechnie": "Royal Pyrotechnie", "red rhino": "Red Rhino Fireworks", "sfx fireworks": "SFX Fireworks", "bothers pyrotechnics": "Brothers Pyrotechnics", "wholesale phantom": "Phantom Fireworks", "bothers": "Brothers Pyrotechnics", "heavyweight": "Heavyweight Fireworks", "panda": "Panda Fireworks", "big king": "Big King Fireworks"}

def brand(raw: str) -> str:
    """One spelling per maker: "phantomfireworks", "PHANTOM" and "Phantom Fireworks" are the same brand."""
    b = re.sub(r"[®™©]", "", raw or "").strip()
    if not b or b.lower() in ("default", "vendor", "fireworks", "n/a", "none", "unknown"): return ""
    b = re.sub(r"(?i)(\w)(fireworks|pyrotechnics)$", r"\1 \2", b)               # PandaFireworks -> Panda Fireworks
    b = re.sub(r"([a-z])([A-Z])", r"\1 \2", b)                                 # BoomWow -> Boom Wow
    key = re.sub(r"\s+", " ", b.lower()).strip()
    if key in ALIASES: return ALIASES[key]
    short = re.sub(r"\s+(fireworks?|pyrotechnics|inc\.?|llc|co\.?)$", "", key)
    if short in ALIASES: return ALIASES[short]
    # "Pro-Level: Dominator", "Great Grizzly / Fire Factory (NCI)": a known brand named inside
    for k, v in sorted(ALIASES.items(), key=lambda kv: -len(kv[0])):
        if len(k) >= 5 and re.search(rf"\b{re.escape(k)}\b", key):
            return v
    if len(re.sub(r"[^a-z]", "", key)) <= 3:
        return ""  # a list's own abbreviation ("MCL", "TG"), not a brand we can name
    c = _canon(b)
    return c.title() if c.isupper() or c.islower() else c

def product_name(raw: str) -> str:
    """Drop what stores tack on: "Pyro Tsunami | 25 Shot Aerial Repeater", "Kapow by Brothers"."""
    n = re.split(r"\s+\|\s+", raw or "")[0]
    n = re.sub(r"(?i)^wholesale firework(s)?( cases?)?\s*[-–:]\s*", "", n)
    n = re.sub(r"^\(\s*[A-Z]{1,4}-?\d{2,6}[A-Z]?\s*\)\s*", "", n)  # "(G-181) Aerial Arsenal"
    n = re.sub(r"(?i)\s+(case|cs)(\s+\d+\s*/\s*\d+)?\s*$", "", n)
    n = re.sub(r"(?i)\s+by\s+(brothers|black cat|winda|raccoon|heavyweight|dominator|world class|legend|fox|cutting edge|[a-z]+ fireworks?)\b.*$", "", n)
    return n.strip()

# Sites that sell only their own brand: the store decides the brand, not the vendor field
# (Big Fireworks' wholesale shop lists the factory that made each item as "vendor").
STORE_BRAND = {"www.fireworks.com": "Phantom Fireworks", "legendfireworks.com": "Legend Fireworks", "foxfireworks.com": "Fox Fireworks",
               "www.redrhinofireworks.com": "Red Rhino Fireworks", "www.worldclassfireworks.com": "World Class Fireworks",
               "www.boomwowfireworks.com": "Boom Wow Fireworks", "madoxfireworks.com": "Mad Ox Fireworks",
               "cuttingedgefireworks.com": "Cutting Edge Fireworks", "skysongfireworks.com": "Skysong Fireworks",
               "www.pandafireworks.com": "Panda Fireworks", "boomerfireworks.com": "Boomer Fireworks", "winda-fireworks.com": "Winda Fireworks",
               "monkeymaniafireworks.com": "Monkey Mania Fireworks", "dominatorfireworks.com": "Dominator Fireworks",
               "www.tntfireworks.com": "TNT Fireworks", "wholesale.bigfireworks.com": "Big Fireworks",
               "pyrodemonfireworks.com": "Pyro Demon Fireworks", "www.skybacon.com": "Sky Bacon Fireworks"}

def store_brand(store: str, raw: str) -> str:
    """The brand of a staged row: a known consumer brand in the vendor field wins, then the site's own brand."""
    b = brand(raw)
    if b and b in set(ALIASES.values()): return b
    if store in STORE_BRAND: return STORE_BRAND[store]
    # a shop that names itself as the brand of everything it sells: brand unknown
    first = re.sub(r"[^a-z0-9]", "", b.lower().split(" fireworks")[0]) if b else ""
    if first and first in store.replace(".", "").replace("-", "") and store not in STORE_BRAND: return ""
    return b
