"""Flashing Thunder (Mitchell, IA) 2026 1.4G consumer catalogue PDF: table Product ID | Description | Time |
Pieces per Case | Video Link, under section headings (Firecrackers, Rockets, ...). No prices ('call for pricing').
The video links are printed text (no link annotations) and often wrap over two lines; they are re-joined here.
Product IDs carry brand prefixes (TG = Top Gun, FT = Flashing Thunder's own line); other prefixes (SS, SW, W,
GN, RC, UF, ...) are kept in brand_code only. The ID column is the maker/importer item number, kept in sku."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d
import pdfplumber

URL = "https://flashingthunder.com/wp-content/uploads/2026/02/2026-Consumer-Catalog-PDF.pdf"
STORE = "flashingthunder.com-2026-catalog-pdf"
BRANDS = {"TG": "Top Gun Fireworks", "FT": "Flashing Thunder"}   # by the first two letters of the ID
X_DESC, X_TIME, X_PCS, X_URL = 120, 222, 262, 305     # column starts (pt)

path = d.download(URL, "flashingthunder-2026.pdf")
rows, seen = [], set()
with pdfplumber.open(str(path)) as pdf:
    cat = ""
    for page in pdf.pages:
        words = page.extract_words(extra_attrs=["size"])
        if not any(w["text"] == "Product" for w in words) and page.page_number == 1: continue
        if page.page_number == 1:                     # skip the letterhead above the table header
            hy = min(w["top"] for w in words if w["text"] == "Product")
            words = [w for w in words if w["top"] > hy + 12]
        items = []                                    # (y, kind, payload)
        for w in words:
            if w["size"] >= 11 and w["x0"] >= X_DESC - 5:
                items.append((w["top"], "head", w))
            elif w["x0"] < X_DESC and w["size"] < 11:
                items.append((w["top"], "id", w))
            else:
                items.append((w["top"], "cell", w))
        heads = sorted({round(y) for y, k, _ in items if k == "head"})
        ids = sorted([w for y, k, w in items if k == "id"], key=lambda w: w["top"])
        # merge heading words on one line
        head_lines = {}
        for y, k, w in items:
            if k == "head": head_lines.setdefault(round(y), []).append(w)
        owned = {id(w): [] for w in ids}
        for y, k, w in items:
            if k != "cell": continue
            # cells are bottom-aligned with the Product ID: a line belongs to the first ID at or below it
            cands = [i for i in ids if y - 4 <= i["top"] <= y + 45
                     and not any(min(i["top"], y) < h < max(i["top"], y) for h in heads)]
            if not cands: continue
            best = min(cands, key=lambda i: i["top"])
            owned[id(best)].append(w)
        events = sorted([(h, "head") for h in heads] + [(i["top"], "id", i) for i in ids], key=lambda e: e[0])
        for ev in events:
            if ev[1] == "head":
                cat = " ".join(w["text"] for w in sorted(head_lines[ev[0]], key=lambda w: w["x0"])); continue
            idw = ev[2]
            cells = sorted(owned[id(idw)], key=lambda w: (round(w["top"]), w["x0"]))
            desc = " ".join(w["text"] for w in cells if w["x0"] < X_TIME)
            tim = " ".join(w["text"] for w in cells if X_TIME <= w["x0"] < X_PCS)
            pcs = " ".join(w["text"] for w in cells if X_PCS <= w["x0"] < X_URL)
            link = "".join(w["text"] for w in sorted([w for w in cells if w["x0"] >= X_URL], key=lambda w: w["top"]))
            sku = idw["text"]
            m = re.match(r"([A-Z]+)(?=[-\d])", sku)
            code = m.group(1) if m else ""
            vids = re.findall(r"https?://(?:www\.)?(?:youtube\.com|youtu\.be)\S*?(?=https?://|$)", link)
            other = [u for u in re.findall(r"https?://\S*?(?=https?://|$)", link) if u not in vids]
            shots = re.search(r"(?<![/\d])(\d+)\s*(?:shots?|'s)(?=\W|$)", desc, re.I)
            if (sku, desc) in seen: continue
            seen.add((sku, desc))
            rows.append(d.row(STORE, URL, name=desc, brand=BRANDS.get(code[:2], ""), brand_code=code, sku=sku,
                              category=cat, shots=shots.group(1) if shots else "", duration=tim,
                              video=vids[0] if vids else "", videos=vids, link=other[0] if other else "",
                              pack=(pcs + " pieces per case") if pcs else "", case_price="", unit_price="",
                              price="", price_note="no price in catalogue (call Flashing Thunder for pricing)",
                              catalog_page=page.page_number))
d.write("flashingthunder-2026", rows)
