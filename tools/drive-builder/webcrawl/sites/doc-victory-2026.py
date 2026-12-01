"""Victory Fireworks Inc. (Richmond Hill, Ontario) wholesale 2026 order form, XLSX ('Victory Wholesale 2026' sheet):
Victory's own sequential item #, name, CASE count (pieces per case), suggested RETAIL price per piece (CAD) and a
one-letter code (P/M/B/V/H, meaning not stated on the form). The form works out the order value at retail and then
takes a dealer discount, so no wholesale or case price is printed. Two product columns per sheet row (A-E and J-N)."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re, warnings; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d, openpyxl
URL = "https://victoryfireworks.com/downloads.html?download=10%3A2023-wholesale-excel-format"
STORE = "victoryfireworks-com-2026-wholesale-order-form"
SKIP_SECTIONS = re.compile(r"(?i)SIGNS|PROMOTIONAL")      # glow sticks, signs: net-priced non-fireworks

def tcase(s):
    s = re.sub(r"\s+", " ", str(s)).strip()
    return re.sub(r"[A-Za-z]+(?:'[A-Za-z]+)?", lambda m: m.group(0) if m.group(0) in ("BEM", "UFO", "CDC", "USA") else m.group(0).capitalize(), s)

warnings.filterwarnings("ignore")                         # embedded WMF logo is dropped by openpyxl
wb = openpyxl.load_workbook(d.download(URL, "victory-wholesale-2026.xlsx"), data_only=True)
rows = []
for ws in wb:
    year = next((str(v) for r in ws.iter_rows(max_row=18, values_only=True) for v in r if isinstance(v, int) and 2000 < v < 2100), "")
    for base in (0, 9):                                   # left block A-E, right block J-N
        cat = ""
        for r in ws.iter_rows(values_only=True):
            cells = list(r[base:base + 5]) + [None] * 5
            item, name, case, retail, code = cells[:5]
            if isinstance(item, str) and item.strip() and not isinstance(name, str):
                cat = re.sub(r"\s*\*\*.*$", "", item).strip(); continue   # section heading
            if not isinstance(item, (int, float)) or not isinstance(name, str) or not name.strip(): continue
            if SKIP_SECTIONS.search(cat): continue
            if not isinstance(retail, (int, float)): continue
            nm = name.strip()
            shots = re.search(r"(\d+)\s*(?:SHOTS?|BALL)\b", nm, re.I)
            cc = str(int(case)) if isinstance(case, (int, float)) else ""
            unit = f"{retail:.2f}"
            rows.append(d.row(STORE, URL, name=tcase(nm), name_raw=nm, brand="", sku="", dealer_item=str(int(item)),
                              brand_code=(code or "").strip(), distributor="Victory Fireworks", category=tcase(cat),
                              shots=shots.group(1) if shots else "", currency="CAD", pack=cc, case_count=cc,
                              case_price="", unit_price=unit, price=unit,
                              price_tier="order form totals at retail, then applies a dealer discount (rate not printed)",
                              price_note=f"suggested RETAIL price per piece, CAD (column 'RETAIL'), Victory Fireworks wholesale {year} order form xlsx"))
rows.sort(key=lambda r: int(r["dealer_item"]))
d.write("victory-2026", rows)
