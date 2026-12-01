"""'1.4G Consumer Fireworks Inventory' (Excel export posted on a Squarespace site, updated 04-08-2026, file tag CWM;
house label WPI): brand, maker item number, product name, description, duration, case pack, selling price per
case, customer notes. The last pages ('ORDERED 2026 PRODUCTS ARRIVING SPRING!') list items on order, price TBD,
with the category in the notes column. Read from word boxes: one anchor per row (the line with the case pack),
every other word goes to the nearest anchor on the page, column by x (the sheet keeps fixed column positions).
Publisher name is not printed in the document."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d
URL = "https://static1.squarespace.com/static/5bf4406d0dbda3ebca785825/t/69e0f76922d40906061011c3/1776351085219/1.4G+Consumer+Product+Inventory+-+Updated+08+APRIL+2026_CWM.pdf"
STORE = "squarespace-1.4g-consumer-inventory-2026-04-08-cwm"
BRANDS = {"WPI": "WPI", "Winda": "Winda Fireworks", "Wnda": "Winda Fireworks", "T-SKY": "T-Sky Fireworks",
          "Bright Star": "Bright Star Fireworks", "Mecha": "Mecha Fireworks", "MC Fireworks": "MC Fireworks"}
# fixed sheet columns (x, points on a 792-wide page)
X_SKU_END, X_DESC, X_DUR, X_PKG, X_PRICE, X_NOTE = 112, 298, 503, 540, 590, 628
X_BRAND_END = 58
PACK = re.compile(r"^\d+/\d+(?:/\d+)?$")
pages = d.bbox_pages(d.download(URL, "cwm-1.4g-2026-04-08.pdf"))
rows, seen, cat, ordered = [], {}, "", False
for width, words in pages:
    lines = d.lines_of(words)
    anchors, other = [], []
    for y, l in lines:
        t = " ".join(w[4] for w in l)
        if "ORDERED 2026 PRODUCTS" in t: ordered = True; continue
        if pages.index((width, words)) == 0 and y < 120: continue   # title block and column header
        if "highlight" in t or "Item No." in t or "PRE-ORDERS" in t or y < 100 and "Updated" in t:
            if "Purple highlight" in t:
                cat = " ".join(w[4] for w in l if w[4] != "Purple" and w[0] < min(x[0] for x in l if x[4] == "Purple"))
            continue
        if len(l) == 1 and re.fullmatch(r"\d{1,2}", l[0][4]) and l[0][0] < 40: continue      # page number
        if any(X_PKG <= w[0] < X_PRICE and PACK.match(w[4]) for w in l) and l[0][0] < X_SKU_END:
            anchors.append((y, l))
        else:
            other.append((y, l))
    if not anchors: continue
    recs = [{"y": y, "line": l, "words": list(l), "top": y, "bot": y} for y, l in anchors]
    # rows are separated by blank space: a run of lines with no blank line between them belongs to the anchor(s)
    # inside it (word by word to the nearest when there are several), a run without anchor to the nearest row
    runs = []
    for y, l in sorted(other + [(r["y"], None) for r in recs], key=lambda t: t[0]):
        if runs and y - runs[-1][-1][0] < 12: runs[-1].append((y, l))
        else: runs.append([(y, l)])
    loose = []
    for run in runs:
        mine = [r for r in recs if any(l is None and y == r["y"] for y, l in run)]
        if not mine: loose.append(run); continue
        for y, l in run:
            for w in (l or []):
                min(mine, key=lambda r: abs(r["y"] - w[1]))["words"].append(w)
        for r in mine: r["top"], r["bot"] = min(r["top"], run[0][0]), max(r["bot"], run[-1][0])
    for run in loose:
        y0, y1 = run[0][0], run[-1][0]
        r = min(recs, key=lambda r: max(r["top"] - y1, y0 - r["bot"], 0))
        for y, l in run: r["words"].extend(l)
    for r in recs:
        brand_w = [w for w in r["line"] if w[0] < X_BRAND_END]
        sku_w = sorted((w for w in r["words"] if X_BRAND_END <= w[0] < X_SKU_END and abs(w[1] - r["y"]) <= 6),
                       key=lambda w: abs(w[1] - r["y"]))[:1]
        sku = sku_w[0][4] if sku_w else ""
        brand_raw = " ".join(w[4] for w in brand_w)
        ids = {id(w) for w in brand_w + sku_w}
        ws = sorted([w for w in r["words"] if id(w) not in ids], key=lambda w: (round(w[1]), w[0]))
        col = lambda lo, hi: " ".join(w[4] for w in ws if lo <= w[0] < hi)
        name = re.sub(r"\s+", " ", col(X_SKU_END - 4, X_DESC)).strip()
        desc = re.sub(r"\s+", " ", col(X_DESC, X_DUR)).strip()
        line_dur = [w[4] for w in r["line"] if X_DUR <= w[0] < X_PKG]
        dur_txt = " ".join(line_dur) or col(X_DUR, X_PKG)
        pack = next(w[4] for w in r["line"] if X_PKG <= w[0] < X_PRICE and PACK.match(w[4]))
        price_txt = " ".join(w[4] for w in r["line"] if X_PRICE <= w[0] < X_NOTE)
        note = re.sub(r"\s+", " ", col(X_NOTE, 9999)).strip()
        pm = re.search(r"\$\s*([\d,]+(?:\.\d\d)?)", price_txt)
        price = pm.group(1).replace(",", "") if pm else ""
        dm = re.search(r"(\d+)\s*s\b", dur_txt, re.I)
        dur = (dm.group(1) + " s" + (" each" if "each" in dur_txt else "") + ("+" if "+" in dur_txt else "")) if dm else ""
        shots = re.search(r"(\d+)\s*(?:Shots?\b|'S\b|’S\b| 'S\b)", name, re.I) or re.match(r"(\d+)S\b", desc)
        category = note if ordered else cat
        key = (brand_raw, sku)
        if key in seen:                            # in-stock row first, the 2026 on-order list repeats some items
            seen[key]["also_on_order_2026"] = True if ordered else seen[key].get("also_on_order_2026", False)
            continue
        rec = d.row(STORE, URL, name=name, brand=BRANDS.get(brand_raw, brand_raw), brand_label=brand_raw, sku=sku,
                    category=" ".join(x.capitalize() for x in category.split()), description=desc[:600],
                    duration=dur, shots=shots.group(1) if shots else "", pack=pack, case_price=price, unit_price="",
                    price=price, stock_note=(("ordered for 2026, arriving spring" + ("" if price else "; price TBD")) if ordered else note),
                    price_note=("CWM 1.4G inventory 04-08-2026: selling price per case (wholesale)" if price else
                                "CWM 1.4G inventory 04-08-2026: no price listed (" + (price_txt or "blank") + ")"))
        seen[key] = rec
        rows.append(rec)
d.write("cwm-1.4g-2026-04", rows)
