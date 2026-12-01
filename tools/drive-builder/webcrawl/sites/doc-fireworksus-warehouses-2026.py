"""Fireworks.us photo catalogues, one per warehouse (pdfs.fireworks.us/catalog-warehouse-a.pdf ... -e.pdf,
'Inventory as of October 23, 2026'). Each page is a grid of product cards (4 per row): NAME (13.5 pt caps),
promo line, 'Case Quantity: ...', description (often cut off with '... Read More'), 'Duration: ...',
'SKU: <code>', 'Our Price: $<case price>', then the section (category) name. Each card links to its
fireworks.us product page (link annotation), kept in product_url. Codes are fireworks.us item codes: brand
prefix + maker number where the prefix is a brand code (DM5019 = Dominator 5019), or a plain number.
One row per SKU across all five warehouses; warehouses lists every catalogue an item appears in."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d
import pdfplumber

URL = "https://pdfs.fireworks.us/catalog-warehouse-%s.pdf"
STORE = "fireworks.us-warehouse-catalogs-2026"
# fireworks.us code prefixes whose brand is unambiguous (checked against brand fields on fireworks.us product pages)
PREFIX_BRAND = [(r"DM", "Dominator Fireworks"), (r"BP", "Brothers Pyrotechnics"), (r"OX", "Mad Ox Fireworks"),
                (r"RA", "Raccoon Fireworks"), (r"FT(?:PL|PRO|PR)?", "Flashing Thunder"), (r"BS", "Bright Star Fireworks"),
                (r"TG", "Top Gun Fireworks"), (r"P(?=\d)", "Winda Fireworks"), (r"P-L", "Winda Fireworks"),
                (r"PP", "Pyro's Pride")]


def brand_of(sku):
    for p, b in PREFIX_BRAND:
        if re.match(p + r"(?:-?[A-Z]?-?)?\d", sku) or re.match(p + r"-", sku): return b
    return ""


def is_name(w): return (w[3] - w[1]) > 14          # 13.5 pt heading words (body text is 10.5 pt)


def text(lines): return " ".join(" ".join(w[4] for w in ln) for _, ln in lines)


rows, by_sku = [], {}
for wh in "abcde":
    url = URL % wh
    path = d.download(url, "fireworksus-warehouse-%s.pdf" % wh)
    pages = d.bbox_pages(path)
    first = " ".join(w[4] for w in pages[0][1])
    asof = re.search(r"Inventory as of (\w+ \d+, \d{4})", first)
    with pdfplumber.open(str(path)) as pdf:
        for pno, (width, words) in enumerate(pages):
            fy = [w[1] for w in words if w[4] == "Catalog" and w[1] > 540]      # page footer line
            words = [w for w in words if not (fy and abs(w[1] - fy[0]) < 3)]
            skus = [(i, w) for i, w in enumerate(words) if w[4] == "SKU:"]
            if not skus: continue
            links = [h for h in pdf.pages[pno].hyperlinks if h.get("uri")]
            cols = sorted({round(w[0]) for _, w in skus})
            for i, sw in skus:
                x0 = sw[0] - 10
                nxt = [c for c in cols if c > sw[0] + 20]
                x1 = (nxt[0] - 10) if nxt else width
                col = [w for w in words if x0 <= w[0] < x1]
                # card top: the first heading line above this SKU that is below the previous card's SKU in this column
                prev = [w[1] for w in col if w[4] == "SKU:" and w[1] < sw[1] - 5]
                top = max(prev) + 30 if prev else 0
                nexts = [w[1] for w in col if w[4] == "SKU:" and w[1] > sw[1] + 5]
                heads_below = [w[1] for w in col if is_name(w) and w[1] > sw[1] + 50
                               and not re.match(r"\$|Our$|Price:$|\d", w[4])]   # skip the big price line
                bottom = min(heads_below + nexts + [1e9]) - 2
                card = d.lines_of([w for w in col if top <= w[1] < bottom])
                above = [(y, l) for y, l in card if y < sw[1] - 2]
                same = [(y, l) for y, l in card if abs(y - sw[1]) <= 2]
                below = [(y, l) for y, l in card if y > sw[1] + 2]
                sku = " ".join(w[4] for w in same[0][1] if w[4] != "SKU:").strip() if same else ""
                if not sku: continue
                name = text([(y, [w for w in l if is_name(w)]) for y, l in above]).strip()
                body = text([(y, [w for w in l if not is_name(w)]) for y, l in above]).strip()
                btxt = [" ".join(w[4] for w in l) for y, l in below]
                m = re.search(r"\$\s*(\d{1,3}(?:[, ]\d{3})*|\d+)[. ](\d\d)\b", " ".join(btxt))
                price = (re.sub(r"[, ]", "", m.group(1)) + "." + m.group(2)) if m else ""
                cat = next((t for t in btxt if "Price" not in t and "$" not in t), "")
                if re.fullmatch(r"Warehouse [A-E]|Fireworks\.us|\w", cat): cat = ""   # section name missing or cut
                cq = re.search(r"Case Quantity:\s*(.*?\.)(?=\s|$)", body)
                pack = cq.group(1).strip() if cq else ""
                dur = re.search(r"Duration:\s*(.+?)(?:\.\s+(?=[A-Z])|\.?$)", body)
                desc = body
                desc = re.sub(r"(?:Receive )?FREE SHIPPING.*?(?:item!|IN(?: \$500\+)?!)\s*", "", desc, flags=re.I)
                desc = re.sub(r"Receive free shipping on this item!\s*", "", desc, flags=re.I)
                desc = re.sub(r"Case Quantity:\s*" + re.escape(pack) + r"\s*", "", desc) if pack else desc
                truncated = bool(re.search(r"Read\s+More\s*$", desc))
                desc = re.sub(r"\s*Read\s+More\s*$", "", desc).strip()
                shots = re.search(r"\b(\d+)\s*SHOTS?\b", name, re.I)
                # product-page link: annotation over this card's column
                purl = ""
                for h in links:
                    if x0 - 5 <= h["x0"] < x1 and "fireworks.us" in h["uri"]:
                        purl = h["uri"]; break
                vids = [h["uri"] for h in links if x0 - 5 <= h["x0"] < x1 and re.search(r"youtu", h["uri"])]
                if sku in by_sku:
                    r = by_sku[sku]
                    if "Warehouse " + wh.upper() not in r["warehouses"]: r["warehouses"].append("Warehouse " + wh.upper())
                    continue
                r = d.row(STORE, url, name=name, brand=brand_of(sku), sku=sku, category=cat,
                          shots=shots.group(1) if shots else "", duration=dur.group(1).strip() if dur else "",
                          description=desc[:800], video=vids[0] if vids else "", product_url=purl,
                          case_price=price, unit_price="", pack=pack, price=price,
                          price_note="fireworks.us 'Our Price' per CASE (case quantity in pack), catalogue inventory as of "
                                     + (asof.group(1) if asof else "October 23, 2026"),
                          description_truncated=truncated, warehouses=["Warehouse " + wh.upper()],
                          catalog_page=pno + 1)
                by_sku[sku] = r
                rows.append(r)
d.write("fireworksus-warehouses-2026", rows)
