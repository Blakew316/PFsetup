"""Wild Willy's / Flashing Fireworks 2025 wholesale catalogue (Shopify CDN PDF, 108 pp.). Unlike the 2024 file
(doc-wwf-2024.py, item no. + name only), the 2025 layout keeps each item in a tidy block, so it is read from word
boxes: heading 'FF2278 - Twisted Lemon' in the large (~22 pt) face, a second large line continues the name
('FF500 - Barber Pole / Salute Tube'); then the description (13 pt), '16 Shots' / '6 Breaks' / '90 Second Duration',
the size '5" x 5" x 6"' and 'Packaging: 12/1'. A block spans from its heading to the next heading below in the same
column (columns are split at the next heading on the same row). Category = the page's section heading.
Item numbers (FF..., SP..., FB..., PS..., PR...) are Flashing Fireworks' own -> sku. No prices; the per-item QR
codes are not decoded (the catalogue says they redirect to the item video)."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d

URL = "https://cdn.shopify.com/s/files/1/0462/0458/4086/files/WWF2025-CATALOG.pdf?v=1733707588"
STORE = "wwf-2025-catalog-pdf"
PDF = d.download(URL, "wwf-2025.pdf")
CODE = re.compile(r"[A-Z]{2,3}\d{3,5}[A-Z]?")
BIG = 19          # name face height (pt); description 13, numbers 15


def h_of(w): return w[3] - w[1]


rows, seen = [], set()
for pno, (width, words) in enumerate(d.bbox_pages(PDF), 1):
    lines = d.lines_of(words)
    top = [" ".join(w[4] for w in l) for y, l in lines if y < 70]
    cat = next((t.split("  ")[0] for t in top if t == t.upper() and re.search(r"[A-Z]{4}", t) and "WWW" not in t), "")
    cat = re.sub(r"^(.+?)\s+\1$", r"\1", cat)                     # 'ARTILLERY SHELLS ARTILLERY SHELLS'
    heads = []
    for y, ln in lines:
        for k, w in enumerate(ln):
            if not CODE.fullmatch(w[4]) or h_of(w) < BIG: continue
            nxt = ln[k + 1] if k + 1 < len(ln) else None
            if nxt and nxt[4] in ("-", "–") or nxt is None or nxt[4].startswith(("-", "–")): heads.append(w)
    # header centre of each heading (code .. last word of its title on the same line, up to the next heading)
    centre = {}
    for h in heads:
        row_ws = sorted([w for w in words if abs(w[1] - h[1]) < 4 and w[0] >= h[0]], key=lambda w: w[0])
        stop = next((w[0] for w in row_ws if w is not h and CODE.fullmatch(w[4]) and w in heads), 1e9)
        last, ext = h, h
        for w in row_ws:
            if w[0] >= stop or w[0] - last[2] > 40: break
            last = w
        centre[id(h)] = (h[0] + last[2]) / 2
    # second title lines (large face, centred under the heading): segments split at gaps > 30 pt, each given to the
    # heading of that row whose centre is nearest
    extra = {id(h): [] for h in heads}
    for y, ln in lines:
        big = [w for w in ln if h_of(w) >= BIG and not CODE.fullmatch(w[4])]
        if not big: continue
        cands = [h for h in heads if 4 < y - h[1] < 45]
        if not cands: continue
        segs, cur = [], [big[0]]
        for w in big[1:]:
            if w[0] - cur[-1][2] > 30: segs.append(cur); cur = [w]
            else: cur.append(w)
        segs.append(cur)
        for sg in segs:
            c = (sg[0][0] + sg[-1][2]) / 2
            hh = min(cands, key=lambda h: abs(centre[id(h)] - c))
            if abs(centre[id(hh)] - c) < 150: extra[id(hh)] += [w[4] for w in sg]
    for h in heads:
        same_row = sorted([g for g in heads if abs(g[1] - h[1]) < 30], key=lambda g: g[0])
        i = same_row.index(h)
        # titles are centred over their text, which starts well left of the item number: split columns halfway
        # between neighbouring title centres
        x_lo = 0 if i == 0 else (centre[id(same_row[i - 1])] + centre[id(h)]) / 2
        x_hi = (centre[id(h)] + centre[id(same_row[i + 1])]) / 2 if i + 1 < len(same_row) else width
        below = [g[1] for g in heads if g[1] > h[1] + 30 and x_lo - 40 <= centre[id(g)] < x_hi]
        y_hi = min(below) - 4 if below else 1e9
        mine = d.lines_of([w for w in words if x_lo <= w[0] < x_hi and h[1] - 3 <= w[1] < y_hi])
        name, desc, rest, started_desc = [], [], [], False
        for yy, l in mine:
            big = [w for w in l if h_of(w) >= BIG]
            if abs(yy - h[1]) < 4:
                name += [w[4] for w in l if w[0] > h[0]]; continue
            if big and not started_desc and yy - h[1] < 45:
                continue                                              # handled via `extra`
            t = " ".join(w[4] for w in l)
            if l and 12 <= h_of(l[0]) < 14.5: desc.append(t); started_desc = True
            else: rest.append(t)
        name_line = [t for t in name if t not in ("-", "–")]
        stop_at = next((i for i, t in enumerate(name_line) if CODE.fullmatch(t)), len(name_line))
        nm = re.sub(r"\s+", " ", " ".join(name_line[:stop_at] + extra[id(h)])).strip(" -–")
        blob = " ".join(rest)
        code = h[4]
        if code in seen: continue
        seen.add(code)
        shots = re.search(r"(\d+)\s*Shots?\b", blob, re.I)
        brk = re.search(r"(\d+)\s*Breaks?\b", blob, re.I)
        dur = re.search(r"(\d+)\s*(Second|Minute)s?\s*Duration", blob, re.I)
        pack = re.search(r"Packaging:\s*(\d+\s*/\s*[\d/]+)", blob)
        size = re.search(r"(\d[\d./ ]*[\"”]?\s*x\s*\d[\d./ ]*[\"”]?(?:\s*x\s*\d[\d./ ]*[\"”]?)?)", blob)
        notes = [t for t in ("BEST SELLER", "NEW", "EXCLUSIVE") if re.search(r"\b" + t.replace(" ", r"\s*") + r"\b", re.sub(r"SELLETR", "SELLER", blob))]
        rows.append(d.row(STORE, URL, name=nm, brand="Flashing Fireworks", sku=code, category=cat.title(),
                          shots=shots.group(1) if shots else "", breaks=brk.group(1) if brk else "",
                          duration=(f"{dur.group(1)} s" if dur.group(2).lower().startswith("s") else f"{dur.group(1)} min") if dur else "",
                          description=re.sub(r"\s+", " ", " ".join(desc)).strip()[:800],
                          pack=pack.group(1).replace(" ", "") if pack else "", size=size.group(1).strip() if size else "",
                          case_price="", unit_price="", retail_price="", price="", price_note="no prices in the catalogue",
                          pdf_page=pno, flags=notes))
d.write("wwf-2025", rows)
