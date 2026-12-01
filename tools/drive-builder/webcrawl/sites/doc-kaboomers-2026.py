"""Kaboomers Fireworks (kaboomersfireworks.net) '2026 RETAIL PRICES FOR STAPLES TO PRINT' (.xls, one sheet). The sheet is
a print layout of eight side-by-side blocks, each category | NAME | price. Category labels sit in the first column of a
block on the row where the group starts and wrap over rows ('Small' / 'Multi-' / 'Shot', 'Sky ' / 'Lantern'); a
fragment is joined to the one on the row above when that one is a known label start (Sky, Roman, Small, Large,
Multi-, Special, Late, New, 60 Gram, Multi-Break), otherwise it starts a new group.
Prices are Kaboomers' 2026 retail prices for the item as named (each / pack / brick / roll); firecracker lines also
print a per-pack price in the name ('BLACK CAT 20/100 ($2.35 pack)') which goes to pack_price with the packing in
pack. The 'Late New Items' block gives the category in brackets after the name ('(Small Multi)'), kept as
category_hint. No item numbers, brands, UPCs or links."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d, xlrd

URL = "https://kaboomersfireworks.net/wp-content/uploads/2026/06/2026-RETAIL-PRICES-FOR-STAPLES-TO-PRINT-Final-Web.xls"
STORE = "kaboomersfireworks-2026-retail-prices"
BLOCKS = (0, 3, 6, 9, 13, 16, 19, 22)                   # label column; name = +1, price = +2
STARTS = {"Sky", "Roman", "Small", "Large", "Multi-", "Special", "Late", "New", "60 Gram", "Multi-Break"}


def text(v):
    if isinstance(v, float) and v.is_integer(): v = int(v)
    return re.sub(r"\s+", " ", str(v)).strip() if v is not None else ""


s = xlrd.open_workbook(str(d.download(URL, "kaboomers-2026-retail.xls"))).sheet_by_index(0)
rows = []
for c in BLOCKS:
    groups, prev_frag, prev_row = [], "", -9            # [(start row, full label)]
    for i in range(s.nrows):
        frag = text(s.cell_value(i, c))
        if not frag: continue
        if prev_row == i - 1 and prev_frag in STARTS:
            st, lb = groups[-1]
            groups[-1] = (st, lb + ("" if lb.endswith("-") else " ") + frag)
        else:
            groups.append((i, frag))
        prev_frag, prev_row = frag, i
    for i in range(s.nrows):
        label = next((lb for st, lb in reversed(groups) if st <= i), "")
        raw, price = text(s.cell_value(i, c + 1)), s.cell_value(i, c + 2)
        if not raw or not isinstance(price, float): continue
        extra = {}
        m = re.search(r"\(\$\s*([\d.]+)\s*pack\)", raw)
        if m: extra["pack_price"] = f"{float(m.group(1)):.2f}"; raw2 = raw[:m.start()]
        else: raw2 = raw
        m = re.search(r"\s*\(((?:Novelty|Smoke|Small Multi|Large Multi|Fountain)[^)]*)\)\s*$", raw2)
        if m: extra["category_hint"] = m.group(1); raw2 = raw2[:m.start()]
        m = re.search(r"\s*\((Roll|\d+ per (?:bundle|pack))\)\s*$", raw2, re.I)
        sold = m.group(1) if m else ""
        if m: raw2 = raw2[:m.start()]
        pk = re.search(r"\s(\d+[/\\]\d+)\s*$", raw2)
        pack = pk.group(1).replace("\\", "/") if pk else ""
        name = (raw2[:pk.start()] if pk else raw2).strip()
        shots = re.search(r"(\d+)\s*SHOTS?\b", name, re.I)
        price = f"{price:.2f}"
        rows.append(d.row(STORE, URL, name=name, name_raw=raw, brand="", sku="", category=label,
                          shots=shots.group(1) if shots else "", pack=pack, sold_as=sold,
                          retail_price=price, unit_price=price, case_price="", price=price,
                          price_note="Kaboomers 2026 retail price for the item as named"
                                     + (f" (packing {pack}" + (f"; per-pack price {extra['pack_price']} in pack_price)" if 'pack_price' in extra else ")") if pack else "")
                                     + (f" ({sold})" if sold else ""), **extra))
d.write("kaboomers-2026", rows)
