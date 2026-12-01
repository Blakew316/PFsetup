"""The private master spreadsheet: every product we know, with codes, videos, retail and supplier prices.

Joins the product database, the supplier price lists (prices read here only) and the web crawl.
Writes to the scratchpad; nothing here is committed (prices and supplier costs stay private).
"""
import os, collections, csv, glob, json, re, statistics, sys
from pathlib import Path
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))
from pf_builder.productdb import name_key, GENERIC_WORDS
from pf_builder.sources import canonical_brand, normalize_gtin, _clean_shop_name
from pf_builder.pricelist import parse_pricelist, source_label

HERE = Path(os.environ.get("PF_CRAWL_DIR", os.path.expanduser("~/.cache/pf-crawl")))
UP = os.environ.get("PF_PRICELISTS", ".").rstrip("/") + "/"
DB = str(Path(__file__).resolve().parents[1] / "pf_builder" / "data" / "products.csv")
# Stores that sell by the case (wholesale); their prices are kept apart from shelf prices.
CASE_STORES = {"wholesale.bigfireworks.com", "flashingfireworks.com", "wfboom.com", "uswholesalefireworks.com",
               "americanwholesalefireworks.com", "wincofireworks.com", "www.fireworks.us",
               "supershowfireworks.com", "area51fireworks.com", "nitrofireworkstore.com", "starspanglednovelties.com",
               "freedomfirstfireworks.com", "fireworkswholesale.com", "www.connfireworks.com", "wholesale.sandboxfireworks.com",
               "realdealfireworks.com", "www.lynchimportsllc.com", "joedirtfireworks.com"}

def core(name):
    k = name_key(re.sub(r"[®™©]", "", name or ""))
    k = re.sub(r"\b\d+\s*(shots?|s|g|gram|grams|pk|pack|ct|count|pcs?|inch|in|mm)\b", " ", k)
    k = re.sub(r"\bby [a-z ]+$", " ", k)
    words = [w for w in k.split() if w not in GENERIC_WORDS and not re.fullmatch(r"\d+|case|cs|ea|each|piece", w)]
    return " ".join(words)

def brand_key(b):
    k = name_key(canonical_brand(b or ""))
    k = re.sub(r"\b(fireworks?|pyrotechnics?|pyro|inc|llc|co|company|brand)\b", " ", k).split()
    return k[0] if k else ""

def money(v):
    try:
        x = float(str(v).replace("$", "").replace(",", ""))
        return x if 0 < x < 20000 else None
    except Exception:
        return None

SITE_COUNTS = {}
REFUSED = ["miraclefireworks.com", "brightstarfireworks.com", "superiorfireworks.com", "lidufireworks.com",
           "krazykevin.com", "mrfireworks.com", "shockwavefireworks.com", "bigboomfireworks.com", "jjfireworks.com",
           "captainboom.com", "hooksettfireworks.com", "starrfireworks.com", "indyfireworks.com", "okfireworks.com",
           "americanthunderfireworks.com", "pyrouniverse.com", "thefireworksstore.com", "evolutionfireworks.com",
           "fireworkstown.com (429 too many requests)", "twistedthunder.com (bot check)", "kastnerpyrotechnics.com (bot check)",
           "indianafireworks.com", "skybacon.com", "www.scbfireworks.com (bot check)",
           "springfieldfireworks.com (bot check after 200 products)", "atomicfireworks.com (bot check after 265 products)",
           "www.redlanternfireworks.com (product data only through a private data feed)",
           "shop.76fireworks.com (data feed closed to us by robots.txt; names and item numbers from its sitemap)",
           "youtube.com (single-video pages ask for sign-in; channel listings and search were used)"]

def main():
    db = list(csv.DictReader(open(DB)))
    import rows as staged
    rows = staged.load(str(HERE / "out"))
    SITE_COUNTS.update(collections.Counter(r["store"] for r in rows))
    for r in rows:
        r["brand"] = staged.store_brand(r["store"], r.get("brand") or "")
        r["name"] = staged.product_name(r["name"])
    supplier = json.load(open(HERE / "supplier_prices.json"))
    # medium-confidence YouTube search finds: shown for a person to check, never given to the TV
    maybe = {}
    found = os.environ.get("PF_YT_FOUND", str(HERE.parent / "ytsearch" / "found.jsonl"))
    if os.path.exists(found):
        for line in open(found):
            f = json.loads(line)
            if f.get("confidence") in ("medium", "high"):
                for c in [f["sku"], *f["upcs"].split("|")]:
                    if c: maybe.setdefault(c.upper(), f["url"])
    # price-list detail (shots, duration, description) by source label and item number
    detail = {}
    for f in sorted(glob.glob(UP + "*.xls*")):
        if f.endswith("081-1.xlsx"): continue
        label = source_label(Path(f))
        for it in parse_pricelist(Path(f), source=label):
            detail[(label, it.sku)] = it
    # ---- index the database
    by_code, by_core = {}, collections.defaultdict(list)
    for i, r in enumerate(db):
        for c in [r["sku"], *r["upcs"].split("|")]:
            c = c.strip().upper()
            if c: by_code.setdefault(c, i)
        ck = core(r["name"])
        if ck: by_core[ck].append(i)
    # ---- attach crawl rows to database products, or cluster them as new products
    attached = collections.defaultdict(list)
    loose = []
    for r in rows:
        hit = None
        for c in r.get("upcs") or []:
            if c in by_code: hit = by_code[c]; break
        sku = str(r.get("sku") or "").strip().upper()
        if hit is None and len(sku) >= 4 and sku in by_code:
            # same item number: the same product only if the names share a real word
            cand = by_code[sku]
            if set(core(r["name"]).split()) & set(core(db[cand]["name"]).split()):
                hit = cand
        if hit is None:
            ck = core(r["name"])
            cands = by_core.get(ck, []) if len(ck) >= 4 else []
            rb = brand_key(r.get("brand"))
            if rb:
                same = [i for i in cands if brand_key(db[i]["brand"]) == rb]
                cands = same or [i for i in cands if not db[i]["brand"]]
            if len(cands) == 1:
                hit = cands[0]
            elif cands and rb and all(brand_key(db[i]["brand"]) == rb for i in cands):
                # the same maker's product listed more than once: join the best-documented copy
                hit = max(cands, key=lambda i: (bool(db[i]["upcs"]), bool(db[i]["video_url"]), bool(db[i]["sku"])))
        if hit is None: loose.append(r)
        else: attached[hit].append(r)
    clusters, ckey = [], {}
    for r in loose:
        keys = [("u", c) for c in r.get("upcs") or []] + ([("n", brand_key(r.get("brand")), core(r["name"]))] if len(core(r["name"])) >= 3 else [])
        if not keys: keys = [("x", r["url"])]
        idx = next((ckey[k] for k in keys if k in ckey), None)
        if idx is None: idx = len(clusters); clusters.append([])
        clusters[idx].append(r)
        for k in keys: ckey.setdefault(k, idx)
    # An unbranded store listing joins the branded one with the same name when only one
    # brand uses that name ("Neon Fish" next to Pitbull's "Neon Fish 25-Shot").
    named = collections.defaultdict(set)
    for i, c in enumerate(clusters):
        for r in c:
            b = brand_key(r.get("brand"))
            if b: named[core(r["name"])].add((b, i))
    merged = set()
    for i, c in enumerate(clusters):
        if any(brand_key(r.get("brand")) for r in c): continue
        owners = named.get(core(c[0]["name"]), set())
        if len({b for b, _ in owners}) == 1 and len(core(c[0]["name"])) >= 4:
            target = min(j for _, j in owners)
            if target != i:
                clusters[target].extend(c); merged.add(i)
    clusters = [c for i, c in enumerate(clusters) if i not in merged]
    # ---- one output row per product
    out = []
    def assemble(base, web):
        names = [base["name"]] if base else []
        brand = (base or {}).get("brand", "") or next((canonical_brand(w["brand"]) for w in web if w.get("brand") and not re.fullmatch(r"[a-z]+", w["brand"])), "")
        skus = [base["sku"]] if base and base["sku"] else []
        codes = [c for c in (base["upcs"].split("|") if base else []) if c]
        for w in web:
            for c in w.get("upcs") or []:
                if c not in codes: codes.append(c)
        barcodes = [c for c in codes if normalize_gtin(c)]
        other = [c for c in codes if not normalize_gtin(c)]
        sources = (base["sources"].split("|") if base else [])
        it = next((detail[(s.rsplit("-", 0)[0], skus[0])] for s in sources if skus and (s, skus[0]) in detail), None) if skus else None
        if it is None and skus:
            it = next((detail[(s, skus[0])] for s in sources if (s, skus[0]) in detail), None)
        # every item number on the product, in that brand's own lists or lists it came from
        codes_up = [c.upper() for c in skus + other + codes]
        bk = brand_key(brand)
        sup = "; ".join(dict.fromkeys(
            f"{label.replace('pricelist-', '')}: {prices[c]}" for label, prices in supplier.items()
            if label in sources or (bk and bk in label) for c in codes_up if c in prices))
        def is_case(w):
            note = str(w.get("price_note") or "")
            return (w["store"] in CASE_STORES or bool(w.get("wholesale_case"))
                    or (re.search(r"(?i)case price|per case|case pack", note) and not re.match(r"(?i)\s*(unit|retail|sample|suggested|list price)", note)))
        def current(w):  # US dollars and not an old price list
            return (w.get("currency") or "USD") == "USD" and not re.search(r"-(19|200|201|202[0-3])\d?", w["store"] + "-")
        shelf = [(w["store"], money(w.get("price"))) for w in web if not is_case(w) and current(w) and money(w.get("price"))]
        if len(shelf) >= 3:  # one store's per-piece or misread price is not the product's price
            mid = statistics.median(p for _, p in shelf)
            shelf = [(s, p) for s, p in shelf if mid / 4 <= p <= mid * 4]
        case = [(w["store"], money(w.get("price"))) for w in web if is_case(w) and current(w) and money(w.get("price"))]
        listed = [(w["store"] + ("" if (w.get("currency") or "USD") == "USD" else f" ({w['currency']})"), money(w.get("price")))
                  for w in web if money(w.get("price"))]
        videos = [base["video_url"]] if base and base["video_url"] else []
        for w in web:
            if w.get("video") and w["video"] not in videos: videos.append(w["video"])
        shots = (it.shots if it and it.shots else "") or next((w["shots"] for w in web if w.get("shots")), "")
        dur = (it.duration if it and it.duration else "") or next((w["duration"] for w in web if w.get("duration")), "")
        desc = (it.description if it and it.description else "") or max((w.get("description") or "" for w in web), key=len, default="")
        cat = (base or {}).get("category", "") or (it.category if it else "") or next((w["category"] for w in web if w.get("category")), "")
        if not names: names = [_clean_shop_name(web[0]["name"])]
        out.append({
            "Brand": brand, "Product": names[0], "Item number": ", ".join(skus + [o for o in other if o not in skus]),
            "Barcodes": ", ".join(barcodes),
            # what stores call it in their own systems: often the maker's number, not always
            "Store SKUs": ", ".join(list(dict.fromkeys(
                str(w["sku"]).strip().upper() for w in web
                if w.get("sku") and re.search(r"\d", str(w["sku"])) and 3 < len(str(w["sku"]).strip()) <= 20
                and not normalize_gtin(str(w["sku"]).strip())))[:4]),
            "Category": cat, "Shots": shots, "Duration": dur,
            "Shelf price (low)": min(p for _, p in shelf) if shelf else "", "Shelf price (high)": max(p for _, p in shelf) if shelf else "",
            "Shelf price (median)": round(statistics.median(p for _, p in shelf), 2) if shelf else "",
            "Case price online (low)": min(p for _, p in case) if case else "",
            "Supplier price (your price lists)": sup,
            "Demo video": videos[0] if videos else "", "More videos": " ".join(videos[1:4]),
            "Possible video (check)": "" if videos else next((maybe[c.upper()] for c in skus + codes if c.upper() in maybe), ""),
            "Stores selling it": len({w["store"] for w in web}),
            "Prices by store": "; ".join(f"{s}: {p:.2f}" for s, p in sorted(set(listed))),
            "Product page": next((w["url"] for w in web), ""), "Image": next((w["image"] for w in web if w.get("image")), ""),
            "Description": re.sub(r"\s+", " ", desc)[:1000],
            "Sources": ", ".join(dict.fromkeys(sources + [w["store"] for w in web])),
        })
    for i, r in enumerate(db): assemble(r, attached.get(i, []))
    for c in clusters: assemble(None, c)
    # one spelling per brand, as in the database
    sys.path.insert(0, str(Path(__file__).resolve().parent)) if "webcrawl" in str(Path(__file__)) else None
    from unify_brands import key as _bk, PLACEHOLDERS as _ph
    spell = {}
    for brand_, n in collections.Counter(o["Brand"] for o in out if o["Brand"]).most_common():
        spell.setdefault(_bk(brand_), brand_)
    for o in out:
        if o["Brand"]:
            o["Brand"] = "" if _ph.match(o["Brand"].strip()) else spell.get(_bk(o["Brand"]), o["Brand"])
    return out, len(rows), len(loose), len(clusters)

def write(out, path, stats):
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter
    book = openpyxl.Workbook(); ws = book.active; ws.title = "All products"
    heads = list(out[0].keys()); ws.append(heads)
    out.sort(key=lambda r: (r["Brand"] or "~", r["Product"].lower()))
    from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
    def cell(v):
        # a store's text can carry control characters (or a stray list/dict); Excel stores neither
        if v is None or isinstance(v, (int, float)): return v
        v = v if isinstance(v, str) else (", ".join(map(str, v)) if isinstance(v, (list, tuple)) else str(v))
        return ILLEGAL_CHARACTERS_RE.sub("", v)[:32000]
    for r in out: ws.append([cell(r[h]) for h in heads])
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF"); c.fill = PatternFill("solid", fgColor="1C1C1E"); c.alignment = Alignment(wrap_text=True, vertical="top")
    widths = {"Brand": 20, "Product": 34, "Item number": 14, "Barcodes": 30, "Store SKUs": 18, "Category": 18, "Description": 60, "Prices by store": 50,
              "Demo video": 44, "More videos": 40, "Possible video (check)": 40, "Product page": 40, "Image": 30, "Sources": 40, "Supplier price (your price lists)": 34}
    for i, h in enumerate(heads, 1):
        ws.column_dimensions[get_column_letter(i)].width = widths.get(h, 12)
        for cell in ws.iter_cols(min_col=i, max_col=i, min_row=2):
            for c in cell:
                if h in ("Item number", "Barcodes", "Store SKUs"): c.number_format = "@"
                if h.startswith(("Shelf", "Case")) and c.value != "": c.number_format = '"$"#,##0.00'
                if h in ("Demo video", "Product page") and c.value:
                    c.hyperlink = c.value; c.font = Font(color="0563C1", underline="single")
    ws.freeze_panes = "C2"; ws.auto_filter.ref = ws.dimensions
    s = book.create_sheet("Summary")
    for row in stats: s.append(row)
    s.column_dimensions["A"].width = 60; s.column_dimensions["B"].width = 14
    for row in s.iter_rows():
        if row[0].value and row[1].value is None: row[0].font = Font(bold=True)
    src = book.create_sheet("Sites")
    src.append(["Site", "Listings read", "Kind"])
    for site, n in sorted(SITE_COUNTS.items(), key=lambda kv: -kv[1]):
        src.append([site, n, "case / wholesale" if site in CASE_STORES else "store or maker"])
    src.append([]); src.append(["Refused automated reading (skipped, not worked around)", None, None])
    for site in REFUSED: src.append([site, None, "robots.txt or 403"])
    src.column_dimensions["A"].width = 44; src.column_dimensions["C"].width = 22
    book.save(path)

if __name__ == "__main__":
    out, nrows, nloose, nclusters = main()
    n = len(out)
    cnt = lambda f: sum(1 for r in out if f(r))
    stats = [["PF Fireworks master product file", None], ["", ""],
             ["Products", n], ["  with a retail barcode (UPC/EAN)", cnt(lambda r: r["Barcodes"])],
             ["  with an item number", cnt(lambda r: r["Item number"])], ["  with a demo video", cnt(lambda r: r["Demo video"])],
             ["  with a shelf price from a store", cnt(lambda r: r["Shelf price (low)"] != "")],
             ["  with a case price online", cnt(lambda r: r["Case price online (low)"] != "")],
             ["  with your supplier price", cnt(lambda r: r["Supplier price (your price lists)"])],
             ["  with shot count", cnt(lambda r: r["Shots"])],
             ["Barcodes in total", sum(len(r["Barcodes"].split(", ")) for r in out if r["Barcodes"])],
             ["Brands", len({r["Brand"] for r in out if r["Brand"]})], ["", ""],
             ["Web store listings read", nrows], ["  matched to a known product", nrows - nloose], ["  new products found only online", nclusters], ["", ""],
             ["How to read this", None],
             ["Shelf price: what online stores charge per item (low / median / high across stores).", None],
             ["Case price online: wholesale sites that sell by the case.", None],
             ["Supplier price: from your own price lists (FOB/FCA, usually per case). Private: never published.", None],
             ["Barcodes: check-digit valid UPC/EAN codes; spot-check against a box before loading a POS.", None],
             ["Sites that refused automated reading (robots.txt or 403) were skipped, not worked around.", None]]
    path = HERE / "PF-Fireworks-Master.xlsx"
    write(out, path, stats)
    for r in stats[2:17]: print(r)
    print("wrote", path)
