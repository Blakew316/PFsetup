"""Public Google Sheet 'Stock List Consumer' (wholesale price list, multi-brand). Wholesale + tier CASE prices."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re, datetime; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d, openpyxl
URL = "https://docs.google.com/spreadsheets/d/1U7z-Hh5Sqfd1cKxtkDftu3q_Nv7HAHUQZeB6ejcEweY/export?format=xlsx"
wb = openpyxl.load_workbook(d.download(URL, "gsheet-1U7z.xlsx"), data_only=True)
rows = []
for ws in wb:
    it = ws.iter_rows(values_only=True)
    hdr = [str(h or "").strip() for h in next(it)]
    ix = {h: i for i, h in enumerate(hdr)}
    for r in it:
        g = lambda k: r[ix[k]] if k in ix and ix[k] < len(r) else None
        name, sku = g("Name"), g("Product ID")
        if not name: continue
        pk = g("Std Pkng")
        if isinstance(pk, datetime.datetime): pk = f"{pk.month}/{pk.day}"   # sheet turned "12/1" into a date
        fmt = lambda v: f"{v:.2f}" if isinstance(v, (int, float)) else ""
        rows.append(d.row("docs.google.com-1U7z-stocklist", URL.replace("format=xlsx", "format=pdf"),
                          name=str(name).strip(), brand=str(g("Brand") or "").strip().title(),
                          sku=str(sku or "").strip(), price=fmt(g("Wholesale")), category=str(g("Category") or ""),
                          price_note="wholesale CASE price (tier 1/2/3 in tiers); sheet 'Stock List Consumer' 2026",
                          tiers=[fmt(g(k)) for k in ("Tier 1 Case", "Tier 2 Case", "Tier 3 Case")], pack=str(pk or "")))
d.write("gsheet-stocklist", rows)
