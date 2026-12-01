"""Herbie's Fireworks (herbiesfireworks.com, SC/TN) 2026 item cross-reference workbook ('2026 List for Christine to
do catalog', sheet 'YG-FEB.10.26'): HF ITEM# | ITEM NAME | PKG | UNIT | VENDOR#, under category headings.
No prices, UPCs or links.

* sku = VENDOR# (the maker / importer item number, e.g. MB-8361, BP2555, GG05001, MX606). Herbie's own HF ITEM#
  (MS2168, SE2555, ...) goes in dealer_item. A few vendor numbers are HF-/HFF- numbers (Herbie's private-label items
  made by a vendor); they are what the sheet gives as vendor number and stay in sku with sku_note. Rows whose
  VENDOR# is not an item code (empty, 'LED FOAM STICK') get no sku; 'MB-8835A,B,C' / 'GG0231F/ GG6101' give
  sku = the first code and alt_skus = the others (vendor_item_text keeps the cell).
* brand: from the vendor-number prefix where it is unambiguous - MB = Megabanger (MB-#### is Megabanger's item number), BP = Brothers Pyrotechnics,
  GG = Great Grizzly, MX = Mighty Max, FB = Firehawk. Other prefixes (SC, MW, M, WB, FP, BPU, W, K, L, RK, NCI, ...)
  are kept in brand_code. Name suffixes '(BP)', '(MB)', '(F)', '(BF)', '(M)' mark the vendor Herbie's buys from
  (a Great Grizzly item can say '(BP)'); kept as vendor_tag.
* pack = PKG + UNIT ('12 PC', '6 BX'): the number of selling units per case as Herbie's records it. Packings
  written in the name, '(36/1)', are kept in pack_in_name."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d, openpyxl

URL = "https://herbiesfireworks.com/wp-content/uploads/2026/02/2026-List-for-CHristine-to-do-catalog.xlsx"
STORE = "herbiesfireworks-2026-item-xref"
BRANDS = {"MB": "Megabanger", "BP": "Brothers Pyrotechnics", "GG": "Great Grizzly Fireworks", "MX": "Mighty Max", "FB": "Firehawk Fireworks"}
UNITS = {"PC": "pieces", "PK": "packs", "BX": "boxes", "BG": "bags", "BDL": "bundles", "RL": "rolls"}


def vendor_codes(v):
    """'MB-8835A,B,C' -> [MB-8835A, MB-8835B, MB-8835C]; 'GG0231F/ GG6101' -> both; 'GG0269(HF)' -> GG0269."""
    v = re.sub(r"\((?:HF|MB|BP)\)$", "", v).strip()
    m = re.fullmatch(r"([A-Z0-9\-]*\d)([A-Z])((?:,[A-Z])+)", v)
    if m: return [m.group(1) + x for x in [m.group(2)] + m.group(3).strip(",").split(",")]
    parts = [p.strip() for p in re.split(r"/\s+|\s+/\s*", v) if p.strip()]
    ok = [p for p in parts if re.fullmatch(r"[A-Z0-9][A-Z0-9\-/.]*", p) and (re.search(r"\d", p) or re.match(r"[A-Z]+-", p))]
    return ok if len(ok) == len(parts) else []


def title(s):
    return re.sub(r"[A-Za-z]+('[A-Za-z]+)?", lambda m: m.group(0).capitalize(), s)


def text(v):
    if isinstance(v, float) and v.is_integer(): v = int(v)
    return re.sub(r"\s+", " ", str(v)).strip() if v is not None else ""


ws = openpyxl.load_workbook(d.download(URL, "herbies-2026-xref.xlsx")).worksheets[0]
rows, cat = [], ""
for r in list(ws.iter_rows(values_only=True))[1:]:
    hf, nm, pkg, unit, ven = (list(r) + [None] * 5)[:5]
    hf, nm, pkg, unit, ven = text(hf), text(nm), text(pkg), text(unit).strip("'"), text(ven)
    if hf and not nm and not ven: cat = hf.rstrip(":").strip(); continue
    if not nm: continue
    tags = re.findall(r"\((BP|MB|F|FP|BF|M|GG|MAG|SS)\)", nm)
    name = re.sub(r"\s*\((?:BP|MB|F|FP|BF|M|GG|MAG|SS)\)", "", nm)
    pin = re.findall(r"\((\d+/\d+(?:/\d+)?)\)", name)
    name = re.sub(r"\s*\(\d+/\d+(?:/\d+)?\)", "", name)
    name = re.sub(r"\s+", " ", name).strip(" -")
    codes = vendor_codes(ven) if ven else []
    pre = re.match(r"[A-Z]+", ven).group(0) if ven and re.match(r"[A-Z]+", ven) else ""
    extra = {}
    brand = BRANDS.get(pre, "")
    if pre and not brand: extra["brand_code"] = pre
    if tags: extra["vendor_tag"] = tags[0]
    if pin: extra["pack_in_name"] = pin[0]
    if ven and codes != [ven]: extra["vendor_item_text"] = ven
    if len(codes) > 1: extra["alt_skus"] = codes[1:]
    if pre in ("HF", "HFF"): extra["sku_note"] = "vendor number is a Herbie's (HF) private-label number"
    shots = re.search(r"(\d+)\s*(?:SHOTS?|S)\b", nm, re.I)
    grams = re.search(r"(\d+)\s*G\b", nm)
    pack = f"{pkg} {unit}".strip() if pkg else ""
    rows.append(d.row(STORE, URL, name=name, name_raw=nm, brand=brand, sku=codes[0] if codes else "", dealer_item=hf,
                      category=title(cat), shots=shots.group(1) if shots else "", grams=grams.group(1) if grams else "",
                      pack=pack, pack_unit=UNITS.get(unit, unit), case_price="", unit_price="", retail_price="",
                      price="", price_note="no price in Herbie's 2026 item cross-reference list", **extra))
d.write("herbies-2026", rows)
