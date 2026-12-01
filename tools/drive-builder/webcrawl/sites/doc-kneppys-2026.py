"""Kneppy's Fireworks (Morrisdale / Winburne PA) 2026 price workbooks (the .xlsx versions, not the PDFs):
  * 2026 Wholesale.xlsx  - catalog #, item name, case pack '(20/12/12)', CASE prices in three volume columns
    A ($15,000+), B ($6,000+), C (to $6,000), brand name, VIDEO/PHOTO hyperlinks (cell.hyperlink.target).
  * 2026 Retail.xlsx     - item name, packaging, description, vendor brand, RETAIL price (per piece/pack as sold
    in Kneppy's store; a few are text such as '$2.50 ea /$48 BOX'), VIDEO/PHOTO hyperlinks. No item numbers.
  * 2026 PRO-LINE.xlsx   - old SKU / new SKU, name, case pack, CASE prices A ($6,000+), B ($2,000+), C (under
    $2,000), approx grams, duration (sec), video. Brand comes from the section headings (Wizard brand, Raccoon,
    Magnus Nishi-Pyro, T-Sky). The sheet says all pro-line items are 1.4G UN0336, e-matched.
Three stores are written (one jsonl): wholesale, retail and pro-line. The retail sheet has no catalog numbers, so
it cannot be joined by catalog #; instead a retail price is copied onto a wholesale row only when both rows carry
the same YouTube video id and that id occurs exactly once in each sheet (retail_join = 'youtube id').
price = the C-column CASE price (the no-minimum column); all three tiers are in tier_prices.
Catalog numbers are the makers' item numbers (Winda P####, Magnus M####, Raccoon RA#####, T-Sky TS####, ...) and go
in sku; Kneppy's own K### numbers go in dealer_item. Codes written 'A/B' give sku = A and alt_skus = [B]."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re, collections; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d, openpyxl

BASE = "https://www.kneppysfireworks.com/documents/"
U_WH, U_RT, U_PL = BASE + "2026%20Wholesale.xlsx", BASE + "2026%20Retail.xlsx", BASE + "2026%20PRO-LINE.xlsx"
S_WH, S_RT, S_PL = ("kneppysfireworks-com-2026-wholesale-xlsx", "kneppysfireworks-com-2026-retail-xlsx",
                    "kneppysfireworks-com-2026-proline-xlsx")
# brand column -> brand name (only single, unambiguous names; abbreviations and 'A/B' combos stay in brand_code)
BRANDS = {"MAGNUS": "Magnus", "RACCOON": "Raccoon", "WINDA": "Winda", "T-SKY": "T-Sky Fireworks", "TSKY": "T-Sky Fireworks",
          "WORLD CLASS": "World Class", "CUTTING EDGE": "Cutting Edge", "MONKEY MANIA": "Monkey Mania",
          "MAONKEY MANIA": "Monkey Mania", "BRIGHT STAR": "Bright Star", "MAGVALUE": "Mag Value", "MAG VALUE": "Mag Value",
          "SHOGUN": "Shogun", "LIBERTY BELL": "Liberty Bell", "BOOMER": "Boomer", "PYRO PREDATOR": "Pyro Predator",
          "HOPKEE": "Hopkee", "HAMMER&ANVIL": "Hammer & Anvil", "HAMMER & ANVIL": "Hammer & Anvil",
          "PYRO JUNKIE": "Pyro Junkie", "DOMINATOR": "Dominator", "JEETON": "Jeeton", "FIREHAWK": "Firehawk",
          "BIGS": "Bigs", "AMERICAN HD": "American HD", "NEON BY MAGNUS": "Magnus", "X-TREME WEAR": "X-Treme Wear"}
STOCKY = re.compile(r"(?i)\b(?:only\s+\d+\s*(?:cs|cases?)\s*left|\d+\s*(?:cs|cases?)?\s*left|sold out|out of stock|"
                    r"back in stock|now in stock|in stock|restock\w*|returns?\b)")
TAG = re.compile(r"~\*+\s*([^~*]+?)\s*(?:\*+~?|~|$)|\*{2,}\s*([^*]+?)\s*\*{2,}")
YT = re.compile(r"(?:youtu\.be/|youtube\.com/(?:watch\?v=|shorts/|embed/))([\w-]{11})")


def money(v):
    if isinstance(v, (int, float)): return f"{v:.2f}"
    m = re.search(r"\$?\s*(\d[\d,]*(?:\.\d+)?)", str(v or ""))
    return f"{float(m.group(1).replace(',', '')):.2f}" if m else ""


def text(v):
    if isinstance(v, float) and v.is_integer(): v = int(v)
    return re.sub(r"\s+", " ", str(v)).strip() if v is not None else ""


def link(cell):
    """(video, image) from a VIDEO/PHOTO cell hyperlink."""
    if not cell.hyperlink or not cell.hyperlink.target: return "", ""
    t = cell.hyperlink.target.strip().rstrip("'")
    t = re.match(r"(https?://.+?)(?=https?://|$)", t).group(1)          # one cell repeats the URL twice
    if YT.search(t): return t, ""
    return "", t if re.search(r"\.(?:png|jpe?g|gif|webp)\b", t, re.I) else ""


def clean_name(raw):
    """Strip ~*NEW 2026*~ style tags and stock / promo notes; return (name, notes)."""
    notes = [a or b for a, b in TAG.findall(raw)]
    s = TAG.sub(" ", raw)
    for pat in (r"(?i)\b(?:extra\s+)?20% off\b", r"(?i)\bonly \d+ c(?:s|ases?) left\b", r"(?i)\b\d+ (?:cases? )?left!*",
                r"(?i)\bnow in stock\b", r"(?i)\s+(?:new|returns|restock(?:ed)?)(?: \w+)? 20\d\d!*\s*$",
                r"\?{2,}", r"(?i)\*?\s*20\d\d\s*\*+"):
        for m in re.finditer(pat, s): notes.append(m.group(0).strip(" *!"))
        s = re.sub(pat, " ", s)
    m = re.search(r"\s*~\*?([A-Z0-9 ]*)[~* ]*$", s)          # unterminated '~LOWER PRICE' / '~NEW JULY' tags
    if m: notes.append(m.group(1)); s = s[:m.start()]
    s = re.sub(r"\s+", " ", s).strip(" -~*=")
    return s, [n.strip() for n in notes if n.strip()]


def shots_of(s):
    m = re.search(r"(\d+)\s*(?:SHOTS?|SHT|SH)\b\.?", s, re.I)
    return m.group(1) if m else ""


def brand_of(raw):
    b = text(raw)
    if not b or b.upper() == "NONE": return "", {}
    if STOCKY.search(b) or "?" in b: return "", {"stock_note": b}
    if b.upper() in BRANDS: return BRANDS[b.upper()], {"brand_code": b} if b.upper() != BRANDS[b.upper()].upper() else {}
    return "", {"brand_code": b}


def pack_of(v):
    p = text(v).strip("() ")
    return p


def tiers_note(names, vals):
    return "; ".join(f"{n} {v}" for n, v in zip(names, vals) if v)


rows = []
# ---------------------------------------------------------------- wholesale
ws = openpyxl.load_workbook(d.download(U_WH, "kneppys-2026-wholesale.xlsx")).worksheets[0]
wh_rows, cat, started = [], "", False
TIERS_W = ("A ($15,000+)", "B ($6,000+)", "C (to $6,000)")
for r in ws.iter_rows():
    v = [c.value for c in r] + [None] * 10
    if text(v[0]) == "CATALOG #": started = True; cat = text(v[1]) if text(v[1]) != "CATEGORY/ITEM NAME" else cat; continue
    if not started: continue
    if text(v[1]).startswith("Kneppy's Fireworks, Inc"): break
    num = [x for x in v[3:6] if isinstance(x, (int, float))]
    if v[0] is None and not num:
        if text(v[1]): cat = re.sub(r'\s*"?THUNDERBOMB"? BRANDS VARY', "", text(v[1])).strip("* ")
        continue
    if not text(v[1]): continue
    raw = text(v[1])
    name, notes = clean_name(raw)
    code = text(v[0])
    parts = [p.strip() for p in code.split("/") if p.strip()]
    dealer = [p for p in parts if re.fullmatch(r"K\d{3}", p)]
    maker = [p for p in parts if p not in dealer]
    brand, extra = brand_of(v[6])
    video, image = link(r[7]) if len(r) > 7 else ("", "")
    a, b, c = (money(x) for x in v[3:6])
    is_acc = not code and len({a, b, c}) == 1          # fuse, racks, shirts: one price for every column
    rows_kw = dict(name=name, name_raw=raw, brand=brand, sku=maker[0] if maker else "", catalog_no=code,
                   category=cat.title(), shots=shots_of(raw),
                   duration=(re.search(r"(\d+)\s*SEC", raw, re.I).group(1) + " s") if re.search(r"(\d+)\s*SEC", raw, re.I) else "",
                   video=video, image=image, pack=pack_of(v[2]), case_price=c if not is_acc else "",
                   unit_price=c if is_acc else "", price=c,
                   tier_prices={"A": a, "B": b, "C": c} if len({a, b, c}) > 1 else {},
                   notes=notes, fireworks_class="1.4G consumer" if not is_acc else "",
                   price_note=("Kneppy's 2026 wholesale CASE price, column C (orders up to $6,000, FOB Winburne PA); "
                               "tier_prices A = $15,000+ orders, B = $6,000+") if not is_acc else
                              "Kneppy's 2026 wholesale price for the listed unit/pack (accessory; same in all columns)",
                   **extra)
    if len(maker) > 1: rows_kw["alt_skus"] = maker[1:]
    if dealer: rows_kw["dealer_item"] = dealer[0]
    wh_rows.append(d.row(S_WH, U_WH, **rows_kw))

# ---------------------------------------------------------------- retail
ws = openpyxl.load_workbook(d.download(U_RT, "kneppys-2026-retail.xlsx")).worksheets[0]
rt_rows, cat, started = [], "", False
for r in ws.iter_rows():
    v = [c.value for c in r] + [None] * 10
    if text(v[0]) == "ITEM NAME": started = True; continue
    if not started or not text(v[0]): continue
    if v[4] is None or text(v[4]) == "":
        if not any(text(x) for x in v[1:6]): cat = text(v[0])          # section heading
        continue
    raw = text(v[0])
    name, notes = clean_name(raw)
    desc = text(v[2])
    _, dn = clean_name(desc) if desc else ("", [])
    brand, extra = brand_of(v[3])
    video, image = link(r[5]) if len(r) > 5 else ("", "")
    ptxt = text(v[4])
    rp = money(v[4])
    pk = text(v[1])
    shots = shots_of(pk) or shots_of(raw) or shots_of(desc)
    note = "Kneppy's 2026 RETAIL price (store price per piece/pack as listed)"
    if not isinstance(v[4], (int, float)):
        extra["retail_price_text"] = ptxt
        note += f"; source text '{ptxt}' - price is its first amount"
    rt_rows.append(d.row(S_RT, U_RT, name=name, name_raw=raw, brand=brand, sku="", category=cat.title(),
                         shots=shots, description=desc, video=video, image=image, pack=pk,
                         retail_price=rp, unit_price=rp, case_price="", price=rp, notes=notes,
                         price_note=note, **extra))

# join retail -> wholesale by YouTube id unique on both sides
def yid(r): m = YT.search(r["video"] or ""); return m.group(1) if m else ""
cw = collections.Counter(yid(r) for r in wh_rows if yid(r))
cr = collections.Counter(yid(r) for r in rt_rows if yid(r))
by_rt = {yid(r): r for r in rt_rows if yid(r) and cr[yid(r)] == 1}
joined = 0
for w in wh_rows:
    k = yid(w)
    if k and cw[k] == 1 and k in by_rt and by_rt[k]["retail_price"]:
        rr = by_rt[k]
        w.update(retail_price=rr["retail_price"], retail_name=rr["name"], retail_pack=rr["pack"], retail_join="youtube id")
        rr["wholesale_catalog_no"] = w["catalog_no"]
        joined += 1

# ---------------------------------------------------------------- pro-line
ws = openpyxl.load_workbook(d.download(U_PL, "kneppys-2026-proline.xlsx")).worksheets[0]
pl_rows, cat, brand_sec, started, seen = [], "", "", False, set()
SEC_BRAND = [("WIZARD", "Wizard"), ("RACCOON", "Raccoon"), ("MAGNUS", "Magnus"), ("T-SKY", "T-Sky Fireworks"), ("MISCELLANEOUS", "")]
for r in ws.iter_rows():
    v = [c.value for c in r] + [None] * 12
    if text(v[0]) == "OLD SKU": started = True; continue
    if not started: continue
    nm = text(v[2])
    if nm.startswith("**ALL PRICES") or nm.startswith("Kneppy's Fireworks, Inc"): break
    num = [x for x in v[4:7] if isinstance(x, (int, float))]
    if not num:
        if nm:
            hit = next((b for k, b in SEC_BRAND if k in nm.upper()), None)
            if hit is not None:
                brand_sec = hit; cat = "Accessories" if "MISCELLANEOUS" in nm.upper() else ""
                if "SHELLS" in nm.upper(): cat = "Shells"
                if "SLICES" in nm.upper(): cat = "Slice Cakes"
            else: cat = nm.title()
        continue
    old, new = text(v[0]), text(v[1])
    old = "" if not re.search(r"[A-Z0-9]{3}", old) or set(old) <= {"*"} else old
    new = "" if new.upper() in ("NA", "N/A", "*", "^", "") else new
    raw = nm
    name, notes = clean_name(raw)
    key = (old, new, name)
    if key in seen: continue
    seen.add(key)
    a, b, c = (money(x) for x in v[4:7])
    is_acc = brand_sec == "" and cat == "Accessories"
    video, image = link(r[9]) if len(r) > 9 else ("", "")
    dur = text(v[8])
    dur = (dur + " s") if re.fullmatch(r"\d+(?:\.\d+)?", dur) else ("instant" if dur.lower() == "instant" else "")
    grams = text(v[7]) if isinstance(v[7], (int, float)) else ""
    kw = dict(name=name, name_raw=raw, brand=brand_sec, sku=new or old, category=cat or ("Accessories" if is_acc else ""),
              shots=shots_of(raw), duration=dur, video=video, image=image, pack=pack_of(v[3]),
              case_price=c if not is_acc else "", unit_price=c if is_acc else "", price=c,
              tier_prices={"A": a, "B": b, "C": c} if len({a, b, c}) > 1 else {}, notes=notes,
              approx_grams=grams, fireworks_class="pro-line" if not is_acc else "",
              price_note=("Kneppy's 2026 PRO-LINE CASE price, column C (orders under $2,000, FOB Winburne PA); "
                          "tier_prices A = $6,000+ orders, B = $2,000+") if not is_acc else
                         "Kneppy's 2026 pro-line accessory price for the listed unit/pack (column C)")
    if old and new and old != new: kw["old_sku"] = old
    if is_acc and old: kw["sku"], kw["dealer_item"] = "", old
    s = kw["sku"] or old
    if s.startswith("RA"): kw["brand"] = "Raccoon"                 # Raccoon blocks sit inside the Wizard section
    elif re.match(r"(?:WPL|PSS|PSC|PCA|PCS)\d*", s): kw["brand"] = "Wizard"
    elif s.startswith("PNC"): kw["brand"] = "Magnus"; kw["line"] = "Nishi-Pyro"
    pl_rows.append(d.row(S_PL, U_PL, **kw))

rows = wh_rows + rt_rows + pl_rows
print(f"wholesale {len(wh_rows)}, retail {len(rt_rows)} (joined to wholesale by video id: {joined}), pro-line {len(pl_rows)}")
d.write("kneppys-2026", rows)
