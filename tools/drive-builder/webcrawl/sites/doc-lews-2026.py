"""Lew's Fireworks (Watertown SD) 2026 documents on lewsfireworks.com, joined by Lew's item code:
  * BARCODES.xls (Apr 2026, ~925 rows): Lew's code, unit + description ('Ea HS Lion of Judah 12 Shot': selling unit
    Ea/Pk/Bx/Dz/Bnd/Ctn/..., sometimes a brand abbreviation HS/BE/DM/TG), barcode. One code often has several barcodes
    (different factories / repacks); codes with an 'SR' suffix (1220SR, 7137ASR, 9020SR2) are the single-retail
    pack of the base item and their barcodes are merged into the base item's row (all kept in `barcodes`).
  * 2026 Suggested Retail Price List.xlsx (order form): item #, NEW flag, brand, item name, packing, EACH suggested
    retail and UNIT suggested retail with the unit (Bx, Dz, Ea, ...). No wholesale prices are printed.
  * 2026 Product Description Catalog.xlsx: category, item no, item name, 'by "Hot Shot"' style brand note, packing,
    description.
One row per Lew's item (base code); rows exist for items found in any of the three files.
Lew's item codes are Lew's own numbers -> dealer_item; sku stays empty, except for Lew's house brands (Hot Shot,
Bullseye) where the item code is the brand's own number and is embedded in the barcode (757201 + code) -> sku = code.
Brand: price-list brand column (full names), else description 'by "..."', else barcode abbreviation HS/BE/DM
(confirmed by the price list: HS = Hot Shot, BE = Bullseye, DM = Dominator); other abbreviations stay in brand_code.
price = UNIT suggested retail (per the unit in `retail_unit`); retail_each = each-piece suggested retail."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re, collections; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d, openpyxl, xlrd

U_BC = "https://lewsfireworks.com/wp-content/uploads/2026/04/BARCODES.xls"
U_RT = "https://lewsfireworks.com/wp-content/uploads/2026/06/2026-Suggested-Retail-Price-List.xlsx"
U_DS = "https://lewsfireworks.com/wp-content/uploads/2026/02/2026-Product-Description-Catalog.xlsx"
STORE = "lewsfireworks-com-2026-barcodes-retail-descriptions"
UNITS = {"Ea", "Pk", "Bx", "Ctn", "Dz", "Bg", "Cs", "Bnd", "Gr", "Rl", "RL", "Crd", "Tb", "Dsp"}
ABBR = {"HS": "Hot Shot", "BE": "Bullseye", "DM": "Dominator"}
HOUSE = {"Hot Shot", "Bullseye"}
BRAND_FIX = {"T-SKY": "T-Sky Fireworks", "WINDA": "Winda Fireworks", "BRIGHT STAR": "Bright Star Fireworks",
             "SHINT STAR": "Shiny Star", "JD FIREWOKRS": "JD Fireworks", "BLAST WAVE": "Blastwave",
             "MAD OX": "Mad Ox", "SHOGUN": "Shogun Fireworks", "RED LANTERN": "Red Lantern"}
NOT_BRAND = {"GENERIC", "MACHINE MADE", "BRAND", "CANNON", "PYRO PACKED", "HERO", "LINK TRIAD"}


def text(v):
    if isinstance(v, float) and v.is_integer(): v = int(v)
    return re.sub(r"\s+", " ", str(v)).strip() if v is not None else ""


def money(v):
    if isinstance(v, (int, float)): return f"{v:.2f}"
    m = re.search(r"\$?\s*(\d[\d,]*\.?\d*)", str(v or ""))
    return f"{float(m.group(1).replace(',', '')):.2f}" if m else ""


def base(code):
    """'1220SR' -> '1220', '7137ASR' -> '7137A', '9020SR2' -> '9020', '4015B' -> '4015B'."""
    return re.sub(r"SR\w*$", "", code)


def brand_of(raw):
    b = text(raw)
    if not b: return "", {}
    if b.upper() in NOT_BRAND: return "", {"brand_code": b}
    return BRAND_FIX.get(b.upper(), b), {}


def shots_of(s):
    m = re.search(r"(\d+)[\s-]*SHOTS?\b", s, re.I)
    return m.group(1) if m else ""


# ---------------------------------------------------------------- barcodes
bc = collections.OrderedDict()
sh = xlrd.open_workbook(str(d.download(U_BC, "lews-barcodes-2026.xls"))).sheet_by_index(0)
for i in range(1, sh.nrows):
    code, desc, upc = (text(x) for x in sh.row_values(i)[:3])
    if not code: continue
    bc.setdefault(base(code), []).append((code, desc, upc))

# ---------------------------------------------------------------- suggested retail list
rt, cat, sub = {}, "", ""
ws = openpyxl.load_workbook(d.download(U_RT, "lews-2026-suggested-retail.xlsx")).worksheets[0]
started = False
for r in ws.iter_rows(values_only=True):
    v = list(r) + [None] * 13
    if text(v[0]) == "Item#": started = True; continue
    if not started: continue
    code = text(v[0])
    if not code:
        if text(v[1]): cat, sub = text(v[1]).title(), ""
        elif text(v[7]) and not text(v[9]) and not text(v[10]): sub = text(v[7]).title()
        continue
    if code in rt: continue
    rt[code] = dict(brand_raw=text(v[6]), name=text(v[7]), pack=text(v[8]), each=money(v[9]), unit=money(v[10]),
                    unit_name=text(v[11]), new=text(v[3]).upper() == "NEW", cat=cat, sub=sub,
                    each_raw=text(v[9]), unit_raw=text(v[10]))

# ---------------------------------------------------------------- description catalogue
ds = {}
ws = openpyxl.load_workbook(d.download(U_DS, "lews-2026-product-description.xlsx")).worksheets[0]
for k, r in enumerate(ws.iter_rows(values_only=True)):
    if k == 0: continue
    v = list(r) + [None] * 7
    code = text(v[2])
    if not code or code in ds: continue
    by = re.search(r'by\s+"([^"]+)"', text(v[4]))
    ds[code] = dict(new=text(v[0]), cat=text(v[1]), name=text(v[3]), by=by.group(1).strip() if by else "",
                    pack=text(v[5]), desc=text(v[6]))

# ---------------------------------------------------------------- join
order = list(rt) + [c for c in ds if c not in rt] + [c for c in bc if c not in rt and c not in ds]
rows = []
for code in order:
    a, b, bars = rt.get(code), ds.get(code), bc.get(code, [])
    extra = {}
    upcs = []
    for c, _, u in bars:
        g = d.normalize_gtin(u)
        if g and g not in upcs: upcs.append(g)
    bad = [u for _, _, u in bars if not d.normalize_gtin(u)]
    # brand
    brand = ""
    if a and a["brand_raw"]:
        brand, extra = brand_of(a["brand_raw"])
    if not brand and b and b["by"]:
        brand = BRAND_FIX.get(b["by"].upper(), b["by"])
    abbr = ""
    for _, desc, _ in bars:
        t = desc.split()
        if len(t) > 1 and t[0] in UNITS and re.fullmatch(r"[A-Z]{2}", t[1]): abbr = t[1]; break
    if abbr:
        extra["brand_code"] = extra.get("brand_code") or abbr
        if not brand and abbr in ABBR: brand = ABBR[abbr]
    # name: price list > description catalogue > barcode description minus unit / abbreviation
    bc_name = ""
    if bars:
        t = bars[0][1].split()
        if t and t[0] in UNITS: t = t[1:]
        if t and t[0] == abbr: t = t[1:]
        bc_name = " ".join(t)
    name = (a and a["name"]) or (b and b["name"]) or bc_name
    house = brand in HOUSE and any(u.startswith("757201") and re.sub(r"\D", "", code) in u for u in upcs)
    pack = (a and a["pack"]) or (b and b["pack"]) or ""
    if not re.search(r"\d+/\d+", pack): pack = ""
    category = (b and b["cat"]) or (a and (a["sub"] or a["cat"])) or ""
    kw = dict(name=name, brand=brand, sku=code if house else "", dealer_item=code, upcs=upcs, category=category,
              shots=shots_of(name) or shots_of(bc_name), description=(b and b["desc"]) or "", pack=pack,
              barcodes=[{"code": c, "description": dd, "barcode": u, "valid": bool(d.normalize_gtin(u))} for c, dd, u in bars],
              case_price="", **extra)
    if bad: kw["barcodes_invalid"] = bad
    if bc_name and bc_name != name: kw["barcode_name"] = bc_name
    if a:
        kw.update(retail_price=a["unit"], unit_price=a["unit"], price=a["unit"], retail_each=a["each"],
                  retail_unit=a["unit_name"], price_list_category=" / ".join(x for x in (a["cat"], a["sub"]) if x))
        if a["unit"]:
            kw["price_note"] = (f"Lew's 2026 SUGGESTED RETAIL price per {a['unit_name'] or 'unit'} (unit column); "
                                f"each-piece suggested retail {a['each'] or a['each_raw'] or 'n/a'}; no wholesale price printed")
        if a["unit_raw"] and not re.fullmatch(r"[\d.]+", a["unit_raw"]): kw["retail_price_text"] = a["unit_raw"]
    else:
        kw.update(retail_price="", unit_price="", price="", price_note="")
    kw["new_2026"] = bool((a and a["new"]) or (b and b["new"].upper().startswith("NEW")))
    kw["sources"] = [s for s, x in (("barcodes", bars), ("suggested_retail", a), ("descriptions", b)) if x]
    rows.append(d.row(STORE, U_BC if bars else (U_RT if a else U_DS), **kw))

n = collections.Counter(tuple(r["sources"]) for r in rows)
print("join:", dict(n))
d.write("lews-2026", rows)
