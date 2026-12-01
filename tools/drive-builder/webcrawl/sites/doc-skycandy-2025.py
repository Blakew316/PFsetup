"""Sky Candy Fireworks II (Lithia FL) 'Consumer Fireworks Order Sheet (Updated 06-07-2025)' (.xls, locked internet
version). Sheet 'Retail': OK to Sell | name | Brand | Packing | Price | Units Ordered | Total | Status |
Sky Candy Per Piece Cost with Shipping | Per Piece Profit | ... | Product In-Stock, under section headings.
Sheet 'Inventory' (same names): Units (Pieces) per case, 'Most Current Case $ Before Shipping', etc.

* unit_price = retail_price = 'Price': Sky Candy's selling price to consumers for one unit as packed ('each',
  'pack of 6', 'Per Box of 12'). price = that unit price.
* unit_cost = Sky Candy's per-piece cost with shipping (Retail sheet). case_cost / units_per_case come from the
  Inventory sheet (case $ before shipping), joined on the exact product name. These are Sky Candy's purchase COSTS,
  not prices it sells at, so case_price stays empty.
* Brand column: World Class, Brothers (= Brothers Pyrotechnics), Boomer, Winda, Sky Bacon, Firehawk, Shogun;
  other values in it are status notes ('FEW LEFT', 'Clearance', 'Generic', 'Winda or WC') or unclear codes
  ('Cannon') and go to stock_note / brand_code. 'FEW LEFT' / '5-Left' in the Packing column also go to stock_note.
* Column AB (unlabelled) holds a second dollar amount for some rows (e.g. 6.99 vs Price 5.00); kept as
  unlabeled_price_col_ab without interpretation.
* Only the live table above the sheet's NOTE is read; the block below it (older / 'NO' not-to-sell rows) is skipped.
  The sheet's password and contact e-mail are not copied. No item numbers, UPCs or links."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d, xlrd

URL = "https://skycandyfireworks.com/wp-content/uploads/2025/06/order_form_2025-06-07-REV-Locked-Version-for-Internet.xls"
STORE = "skycandyfireworks-2025-order-sheet"
BRANDS = {"World Class": "World Class", "Brothers": "Brothers Pyrotechnics", "Boomer": "Boomer", "Winda": "Winda",
          "Sky Bacon": "Sky Bacon", "Firehawk": "Firehawk", "Shogun": "Shogun"}
STATUSY = re.compile(r"(?i)few left|clearance|\d+-?left|generic|misc|\bor\b")


def money(v):
    return f"{v:.2f}" if isinstance(v, (int, float)) and v != "" else ""


def text(v):
    if isinstance(v, float) and v.is_integer(): v = int(v)
    return re.sub(r"\s+", " ", str(v)).strip() if v is not None else ""


book = xlrd.open_workbook(str(d.download(URL, "skycandy-2025-order.xls")))
inv = {}
s = book.sheet_by_name("Inventory")
for i in range(7, s.nrows):
    v = s.row_values(i)
    if text(v[1]) and isinstance(v[13], float): inv.setdefault(text(v[1]), (v[13], v[15], v[5]))

s = book.sheet_by_name("Retail")
rows, cat = [], ""
for i in range(12, s.nrows):
    v = s.row_values(i) + [""] * 30
    if text(v[1]).startswith("NOTE:") or text(v[3]).startswith("NOTE:"): break
    name = text(v[3])
    if not name: continue
    if not isinstance(v[8], float) and not text(v[6]):
        cat = name; continue
    if not isinstance(v[8], float) or v[8] == 0: continue
    braw, pk = text(v[6]), text(v[7])
    notes, extra = [], {}
    brand = BRANDS.get(braw, "")
    if not brand and braw:
        if STATUSY.search(braw): notes.append(braw)
        else: extra["brand_code"] = braw
    if re.search(r"(?i)few left|\d+-?left", pk): notes.append(pk); pk = ""
    if text(v[11]) and text(v[11]).lower() != "in stock": notes.append(text(v[11]))
    shots = re.search(r"(\d+)(?:'s|\s*shots?)\b", name, re.I) or re.match(r"(\d+) Shot ", name)
    dur = re.search(r"(\d[\d.\-]*(?:\s*to\s*\d+)?)\s*(sec|seconds|-?min(?:utes?)?)\b", name, re.I)
    unit = money(v[8])
    iv = inv.get(name)
    if iv:
        extra.update(units_per_case=text(iv[0]), case_cost=money(iv[1]))
    if money(v[27]): extra["unlabeled_price_col_ab"] = money(v[27])
    rows.append(d.row(STORE, URL, name=name, brand=brand, sku="", category=cat.title(), shots=shots.group(1) if shots else "",
                      duration=(dur.group(0)) if dur else "", pack=pk, unit_price=unit, retail_price=unit, case_price="",
                      price=unit, unit_cost=money(v[13]), in_stock_qty=text(v[19]), ok_to_sell=text(v[0]),
                      stock_note="; ".join(notes),
                      price_note="Sky Candy consumer selling price per unit as packed ('" + (pk or "each") + "'), "
                                 "order sheet updated 06-07-2025; unit_cost = Sky Candy's per-piece cost with shipping"
                                 + ("; case_cost = Sky Candy's case cost before shipping (Inventory sheet)" if iv else ""),
                      **extra))
d.write("skycandy-2025", rows)
