"""RKM Fireworks live Google Sheet 'Stock List Articles' (1.4G Articles Pyrotechnic / Pro-Line): category, name, product
ID (maker's number for Pyro Max PM*, Night Owl NO-*, Dominator Pro PFS*; RKM-* codes are RKM's own), brand, standard
packing, ITEM (unit) price, CASE price, tier 1/2/3 case prices, stock in cases and pieces.
Every row is an article pyrotechnic (pro-line 1.4G, sold to trained/licensed users); the sheet has no consumer/pro flag,
so nothing is dropped and each row carries fireworks_class."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re, datetime; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d, openpyxl
URL = "https://docs.google.com/spreadsheets/d/1EomGIj5DYZuXr7kF2D4OwVPqhpO-7lOgwpAQqNPmSJc/export?format=xlsx"
STORE = "rkmfireworks-com-2026-articles-pyrotechnic-sheet"
BRAND_FIX = {"FLOWER KING, CHINA": "Flower King", "GUANDU, CHINA": "Guandu", "PRECOCIOUS PYROTECHNICS, INC": "Precocious Pyrotechnics, Inc.",
             "RES SPECIALTY PYROTECHNICS, INC.": "RES Specialty Pyrotechnics, Inc.", "RKM": "RKM Fireworks"}
KEEP_UP = {"USA", "RKM", "LED", "UFO", "II", "III", "W", "Z", "C", "RES"}

def tcase(s):
    s = re.sub(r"\s+", " ", str(s)).strip()
    return re.sub(r"[A-Za-z]+", lambda m: m.group(0).upper() if m.group(0).upper() in KEEP_UP and len(m.group(0)) > 1 else m.group(0).capitalize(), s)

def money(v):
    if isinstance(v, (int, float)): return f"{v:.2f}"
    try: return f"{float(str(v).replace('$', '').replace(',', '')):.2f}"
    except (TypeError, ValueError): return ""

def text(v):
    if isinstance(v, float): return str(int(v)) if v.is_integer() else f"{v:g}"
    return str(v).strip() if v is not None else ""

wb = openpyxl.load_workbook(d.download(URL, "gsheet-1Eom-rkm-articles.xlsx"), data_only=True)
rows = []
for ws in wb:
    it = ws.iter_rows(values_only=True)
    hdr = [str(h or "").strip() for h in next(it)]
    ix = {h.upper(): i for i, h in enumerate(hdr) if h}
    cases_col = next((h.upper() for h in hdr if h.lower().startswith("cases")), "")
    pcs_col = next((h.upper() for h in hdr if h.lower().startswith("pieces")), "")
    stamp = re.search(r"(\d{1,2}/\d{1,2}/\d{2,4})", cases_col)
    stamp = stamp.group(1) if stamp else ""
    for r in it:
        g = lambda k: r[ix[k]] if k in ix and ix[k] < len(r) else None
        raw, pid = g("NAME"), text(g("PRODUCT ID"))
        if not raw or not pid: continue
        raw = re.sub(r"\s+", " ", str(raw)).strip()
        m = re.search(r"\s+(\d+/\d+)\s*$", raw)               # trailing '1/1', '6/1' = pieces per package
        unit_pack = m.group(1) if m else ""
        name = raw[:m.start()] if m else raw
        pk = g("STD PKNG")
        if isinstance(pk, (datetime.datetime, datetime.date)): pk = f"{pk.month}/{pk.day}"  # sheet turned "4/1" into a date
        pk = text(pk)
        braw = text(g("BRAND"))
        brand = BRAND_FIX.get(braw.upper(), tcase(braw))
        extra = {}
        if "RKM" in pid.upper(): sku, extra["dealer_item"] = "", pid
        else: sku = pid
        unit, case = money(g("ITEM PRICE")), money(g("CASE PRICE"))
        tiers = {k: money(g(f"TIER {k}")) for k in (1, 2, 3)}
        shots = re.search(r"(\d+)\s*Shots?\b", raw, re.I)
        cat = str(g("CATEGORY") or "").strip()
        rows.append(d.row(STORE, URL, name=name, brand=brand, sku=sku, product_id=pid, category=cat,
                          shots=shots.group(1) if shots else "", pack=pk, unit_pack=unit_pack,
                          case_price=case, unit_price=unit, price=case or unit,
                          tier1_case=tiers[1], tier2_case=tiers[2], tier3_case=tiers[3],
                          price_tier=f"tier 1 case {tiers[1]}; tier 2 case {tiers[2]}; tier 3 case {tiers[3]} (case = {case}, item = {unit})",
                          stock_cases=text(g(cases_col)), stock_pieces=text(g(pcs_col)), stock_date=stamp,
                          fireworks_class="1.4G articles pyrotechnic (pro-line)",
                          price_note=f"CASE price, RKM 1.4G Articles Pyrotechnic/Pro-Line stock sheet (stock dated {stamp}); unit_price = sheet 'Item Price'",
                          **extra))
d.write("rkm-articles", rows)
