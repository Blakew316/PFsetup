"""Big Al's Fireworks 2017 price sheet (public Google Sheet 11zUZ1CE..., xlsx export; one tab "Big Als Fireworks
Current Inven[tory]"): Item Name | Item Code | Price | Type. The item codes are the makers' numbers (KM = World
Class, BP = Brothers, CE = Cutting Edge, BM = Boomer, FOA = Fireworks Over America, BC = Black Cat, MX = Mighty Max);
only those prefixes are mapped to a brand, other prefixes stay in brand_code. Price = retail price each (no case
prices or pack sizes in the sheet). The sheet itself prints no year; 2017 is the year the source was catalogued as."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d
import openpyxl

URL = "https://docs.google.com/spreadsheets/d/11zUZ1CE5GotU9BVUQlw2z4w3mQmJsfkjRDhJz7JwTRE/export?format=xlsx"
PAGE = "https://docs.google.com/spreadsheets/d/11zUZ1CE5GotU9BVUQlw2z4w3mQmJsfkjRDhJz7JwTRE"
STORE = "bigals-fireworks-2017-gsheet"
BRANDS = {"KM": "World Class Fireworks", "BP": "Brothers Pyrotechnics", "CE": "Cutting Edge Fireworks",
          "BM": "Boomer Fireworks", "FOA": "Fireworks Over America", "BC": "Black Cat Fireworks", "MX": "Mighty Max"}

wb = openpyxl.load_workbook(d.download(URL, "bigals-2017.xlsx"), read_only=True, data_only=True)
rows = []
for ws in wb.worksheets:
    hdr = None
    for r in ws.iter_rows(values_only=True):
        cells = [("" if v is None else str(v).strip()) for v in r[:4]]
        if hdr is None:
            if cells[0].lower().startswith("item name"): hdr = cells
            continue
        name, code, price, typ = cells
        if not name: continue
        try: price = "%.2f" % float(price)
        except ValueError: price = ""
        pre = re.match(r"[A-Za-z]*", code).group(0).upper()
        extra = {"brand_code": pre} if pre and pre not in BRANDS else {}
        shots = re.search(r"(\d+)\s*shots?\b", name, re.I)
        rows.append(d.row(STORE, PAGE, name=name, brand=BRANDS.get(pre, ""), sku=code, category=typ,
                          shots=shots.group(1) if shots else "", unit_price=price, case_price="", pack="", price=price,
                          price_note="retail price EACH, Big Al's Fireworks 2017 price/inventory Google Sheet", **extra))
d.write("gsheet-bigals-2017", rows)
