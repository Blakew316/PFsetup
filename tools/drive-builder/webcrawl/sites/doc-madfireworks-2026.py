"""Mad Fireworks (madfireworks.com) 2026 'ADD ORDER' form (xlsx, one sheet, two column blocks side by side).
Each block: [qty] | selling unit ('EA', 'BX50', 'BD40', 'PK6') | [qty] | case unit ('CS12') | NAME | case pack
('12/1', '24/40/1'), under section headings (IMPULSE, FIRECRACKERS, MULTI-TUBES, 500 GRAMS, ...).
The form has no item numbers, no brands, no UPCs, no links and NO prices (it is a blank order form for the
company's stands); price fields stay empty and price_note says so. sell_unit / case_unit keep the two order-unit
codes (EA = each, BX = box, BD = bundle, PK = pack, CS = case, followed by the count). A few rows disagree between
case unit and pack (TOP RIDER: CS13 vs 16/1); both are kept as printed."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d, openpyxl

URL = "https://madfireworks.com/wp-content/uploads/2026/06/2026-Add-Order.xlsx"
STORE = "madfireworks-2026-add-order-form"
BLOCKS = [(0, 1, 3, 4, 5), (7, 8, 10, 11, 12)]          # section, sell unit, case unit, name, pack columns


def text(v):
    if isinstance(v, float) and v.is_integer(): v = int(v)
    return re.sub(r"\s+", " ", str(v)).strip() if v is not None else ""


ws = openpyxl.load_workbook(d.download(URL, "madfireworks-2026-add-order.xlsx")).worksheets[0]
grid = [[c.value for c in r] + [None] * 13 for r in ws.iter_rows()]
rows = []
for sc, uc, cc, nc, pc in BLOCKS:
    sec = ""
    for v in grid[2:]:
        if text(v[sc]) and not text(v[nc]): sec = text(v[sc]); continue
        name = text(v[nc])
        if not name: continue
        sell, case = text(v[uc]), text(v[cc])
        if not sell and re.fullmatch(r"(?:EA|[A-Z]{2}\d+)", text(v[uc + 1])) and not case.startswith("CS"):
            sell, case = text(v[uc + 1]), case          # one row has its unit one column to the right
        if case and not case.startswith("CS") and not sell: sell, case = case, ""
        pack = text(v[pc])
        shots = re.search(r"(\d+)\s*SHOTS?\b", name, re.I) or re.match(r"(\d+)\s+SATURN", name, re.I)
        rows.append(d.row(STORE, URL, name=name, brand="", sku="", category=sec.title(), pack=pack,
                          shots=shots.group(1) if shots else "", sell_unit=sell, case_unit=case,
                          case_price="", unit_price="", retail_price="", price="",
                          price_note="no price on Mad Fireworks' 2026 add-order form (blank order form)"))
d.write("madfireworks-2026", rows)
