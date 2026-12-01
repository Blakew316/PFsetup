"""RKM Fireworks live Google Sheet 'Stock List Consumer' (1.4G consumer): category, name, product ID (mostly the maker's
box number, e.g. DM226 / OX292 / CB-5031; RKM-* codes are RKM's own), standard packing, brand, stock on the stamp
date, wholesale CASE price and tier 1/2/3 CASE prices. No unit prices are printed."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re, datetime; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d, openpyxl
URL = "https://docs.google.com/spreadsheets/d/1U7z-Hh5Sqfd1cKxtkDftu3q_Nv7HAHUQZeB6ejcEweY/export?format=xlsx"
STORE = "rkmfireworks-com-2026-consumer-sheet"
KEEP_UP = {"USA", "US", "RKM", "JD", "CO.", "MFG.", "LED", "UFO", "II", "III", "IV", "XL", "XXL", "TNT"}
BRAND_FIX = {"INTERNANTIONAL FIREWORKS MFG. CO.": "International Fireworks Mfg. Co.", "SHOCK WAVE": "Shockwave",
             "SHOCKWAVE": "Shockwave", "IGNITE FIRING SYSTEMS, US": "Ignite Firing Systems"}

def tcase(s):
    s = re.sub(r"\s+", " ", str(s)).strip()
    return re.sub(r"[A-Za-z]+(?:'[A-Za-z]+)?\.?", lambda m: m.group(0) if m.group(0).upper() in KEEP_UP else m.group(0).capitalize(), s)

def money(v):
    if isinstance(v, (int, float)): return f"{v:.2f}"
    try: return f"{float(str(v).replace('$', '').replace(',', '')):.2f}"
    except (TypeError, ValueError): return ""

def text(v):
    if isinstance(v, float) and v.is_integer(): return str(int(v))
    return str(v).strip() if v is not None else ""

wb = openpyxl.load_workbook(d.download(URL, "gsheet-1U7z.xlsx"), data_only=True)
rows = []
for ws in wb:
    it = ws.iter_rows(values_only=True)
    hdr = [str(h or "").strip() for h in next(it)]
    ix = {h: i for i, h in enumerate(hdr)}
    stock_col = next((h for h in hdr if h.lower().startswith("stock")), "")
    stamp = re.search(r"(\d{1,2}/\d{1,2}/\d{2,4})", stock_col)
    stamp = stamp.group(1) if stamp else ""
    for r in it:
        g = lambda k: r[ix[k]] if k in ix and ix[k] < len(r) else None
        raw, pid = g("Name"), text(g("Product ID"))
        if not raw or not pid: continue
        raw = str(raw).strip()
        m = re.search(r"\s+(\d+/\d+)\s*$", raw)               # trailing '1/1', '15/1' = pieces per package
        unit_pack = m.group(1) if m else ""
        name = tcase(raw[:m.start()] if m else raw)
        pk = g("Std Pkng")
        if isinstance(pk, (datetime.datetime, datetime.date)): pk = f"{pk.month}/{pk.day}"  # sheet turned "12/1" into a date
        pk = text(pk)
        braw = text(g("Brand"))
        brand, extra = "", {}
        if braw.upper() == "GENERIC" or not re.search(r"[A-Za-z]", braw):
            if braw: extra["brand_code"] = braw
        else:
            brand = BRAND_FIX.get(braw.upper(), tcase(braw))
        if "RKM" in pid.upper(): sku, extra["dealer_item"] = "", pid
        else: sku = pid
        case = money(g("Wholesale"))
        tiers = {k: money(g(f"Tier {k} Case")) for k in (1, 2, 3)}
        shots = re.search(r"(\d+)\s*SHOTS?\b", raw, re.I)
        dur = re.search(r"(\d+)\s*SEC\b", raw, re.I)
        rows.append(d.row(STORE, URL, name=name, name_raw=raw, brand=brand, sku=sku, product_id=pid,
                          category=str(g("Category") or "").strip(), shots=shots.group(1) if shots else "",
                          duration=f"{dur.group(1)}s" if dur else "", pack=pk, unit_pack=unit_pack,
                          case_price=case, unit_price="", price=case,
                          tier1_case=tiers[1], tier2_case=tiers[2], tier3_case=tiers[3],
                          price_tier=f"tier 1 case {tiers[1]}; tier 2 case {tiers[2]}; tier 3 case {tiers[3]} (wholesale = {case})",
                          stock=text(g(stock_col)), stock_date=stamp, fireworks_class="1.4G consumer",
                          price_note=f"wholesale CASE price, RKM 1.4G consumer stock sheet (stock dated {stamp})", **extra))
d.write("rkm-consumer", rows)
