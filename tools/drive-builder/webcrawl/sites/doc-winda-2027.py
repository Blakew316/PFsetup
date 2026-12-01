"""Winda Fireworks / Bright Star 2027 catalogue PDF on getwinda.com (61 PDF pages = two-page spreads; printed pages
1-95 Winda, 96-115 Bright Star). Read from word boxes: every item number (Winda P####[A-Z], Bright Star BS####[A])
that has a 'PACKING:' field in its block is a product. Name = the line just above the number; shots on the number's
line ('9+9+9+9 SHOT', '27 SHOTS'); PACKING, WEIGHT, UNIT SIZE, CASE SIZE, DURATION and the effect text below it.
Item numbers inside assortment contents lists ('P5514 GOLDEN PEACOCK 1PC') and in the Bright Star contents
index ('BS8050 ENTER THE RING ----98') are not products themselves; the index supplies Bright Star categories and
the '2027 NEW ITEMS' section. Winda's own spreads carrying the '2027 NEW ITEMS' banner (PDF pp. 4-9) mark
new_2027 (the '2026 NEW ITEMS' spreads that follow do not).
Item numbers are the maker's (Winda / Bright Star are Panda Fireworks brands) -> sku. No prices."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re, subprocess; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d
URL = "https://getwinda.com/wp-content/uploads/2026/10/winda-dbf142e660f9e1eec5e0.pdf"
STORE = "getwinda.com-2027-catalog-pdf"
PDF = d.download(URL, "winda-2027.pdf")
CODE = re.compile(r"(?:P|BS)-?[A-Z]?\d{4}[A-Z]?")
QTY = re.compile(r"^\d+\s*(?:PCS?|BOX(?:ES)?|BAGS?|PK)$", re.I)
FIELD = re.compile(r"^(PACKING|WEIGHT|ANGLE|UNIT SIZE|CASE SIZE|DURATION)\s*:", re.I)
COLW = 330
CATW = re.compile(r"CAKES|FOUNTAINS|MISSILES|CANDLES|SHELLS|ASSORTMENTS|PARACHUTES|SPARKLERS|NOVELT|SMOKE|SPINNERS|"
                  r"ROCKETS|CRACKERS|BARRAGE|GENERICS|SNAPS|ARTILLERY|TUBES|REPEATERS|MINES|FLYERS|HELICOPTERS")


def page_text(p):
    return subprocess.run(["pdftotext", "-layout", "-f", str(p), "-l", str(p), str(PDF), "-"],
                          capture_output=True, text=True).stdout


# ---- Bright Star contents index: category column + 'BS#### NAME ----- page'
bs_index, cat = {}, ""
for p in range(1, 62):
    t = page_text(p)
    if "Contents" not in t or "BS" not in t: continue
    for ln in t.split("\n"):
        m = re.match(r"^\s*([A-Z0-9][A-Z0-9 &'/-]*?)?\s{2,}(BS\d{4}[A-Z]?)\s+(.+?)\s*-{3,}\s*(\d{2,3})", ln)
        if not m: continue
        if m.group(1) and m.group(1).strip(): cat = m.group(1).strip()
        bs_index.setdefault(m.group(2), dict(name=m.group(3).strip(), cat=cat, page=m.group(4)))

# ---- product blocks
items = {}
pages = d.bbox_pages(PDF)
for pno, (width, words) in enumerate(pages, 1):
    if not words: continue
    ptxt = page_text(pno)
    new27 = "2027 NEW ITEMS" in ptxt
    lines = d.lines_of(words)
    # category heading per half spread: top line of each half
    cats = {}
    for half in (0, 1):
        top = [w for w in words if w[1] < 45 and (w[0] < width / 2) == (half == 0)]
        t = " ".join(w[4] for w in sorted(top, key=lambda w: w[0]))
        if re.fullmatch(r"[A-Z0-9 &'/,-]{4,}", t) and not CODE.search(t) and CATW.search(t): cats[half] = t.strip()
    heads = []
    for y, ln in lines:
        for k, w in enumerate(ln):
            if not CODE.fullmatch(w[4]): continue
            rest = [x for x in ln[k + 1:] if x[0] < w[0] + COLW]
            rest_t = " ".join(x[4] for x in rest)
            if re.search(r"-{3,}", rest_t) or any(QTY.match(x[4]) for x in rest) or re.search(r"\b\d+\s*PCS?\b", rest_t): continue
            heads.append(w)
    for h in heads:
        x0, y0 = h[0], h[1]
        nxt_x = min([g[0] for g in heads if abs(g[1] - y0) < 8 and g[0] > x0 + 20] + [x0 + COLW])
        below = [g[1] for g in heads if g[1] > y0 + 8 and g[0] < nxt_x and g[0] > x0 - 60]
        y_hi = min(below + [y0 + 400])
        col = [w for w in words if x0 - 6 <= w[0] < nxt_x - 6]
        # name: the capitalised line just above the number, starting at the number's x (a second line above it
        # when close); words of a neighbouring column or the side banner are not contiguous and are dropped
        def name_of(l):
            out, last = [], None
            for w in l:
                if last is None:
                    if abs(w[0] - x0) < 15: out, last = [w], w
                elif w[0] - last[2] < 30: out.append(w); last = w
                else: break
            t = " ".join(w[4] for w in out)
            if not t or not re.match(r"[A-Z0-9#\"'(]", t) or re.search(r"\b(?:kgs?|sec)\.?$", t): return ""
            # capitalised names anywhere in the 34 pt above; a mixed-case line only right above the number
            return t if t == t.upper() or y0 - l[0][1] <= 18 else ""
        above = [(yy, name_of(l)) for yy, l in d.lines_of([w for w in col if y0 - 34 < w[1] < y0 - 2])]
        above = [(yy, t) for yy, t in above if t]
        name_lines = []
        if above:
            name_lines = [above[-1][1]]
            if len(above) >= 2 and above[-1][0] - above[-2][0] <= 14: name_lines.insert(0, above[-2][1])
        name = " ".join(name_lines).strip()
        same0 = " ".join(w[4] for w in col if abs(w[1] - y0) < 4 and w[0] > h[2])
        if not name and same0 and not re.search(r"SHOTS?\b", same0, re.I) and re.search(r"[A-Z]{3}", same0):
            name = same0                         # '#5000 AERIAL TUBE' printed beside the number
        same = " ".join(w[4] for w in col if abs(w[1] - y0) < 4 and w[0] > h[2])
        body = d.lines_of([w for w in col if y0 + 4 < w[1] < y_hi - 30])
        btxt = [" ".join(w[4] for w in l) for _, l in body]
        blob = " ".join(btxt)
        pk = re.search(r"PACKING\s*:\s*([\d/]+)", blob)
        dur = re.search(r"DURATION\s*:\s*([\d.]+)\s*(sec|min|s)\b", blob, re.I)
        if not pk and h[4].startswith("BS"):
            # Bright Star pages print the field labels as artwork: values only (packing, CBM, kgs, 'sec.', size)
            first = [" ".join(w[4] for w in l) for yy, l in body if yy < y0 + 120]
            pk = next((re.match(r"(\d+/\d+(?:/\d+)?)\b", t) for t in first if re.match(r"\d+/\d+(?:/\d+)?\b", t)), None)
            dur = re.search(r"\b(\d+)\s*(sec)\.", " ".join(first))
        if not pk: continue
        shots = re.search(r"([\d+]+)\s*SHOTS?\b", same, re.I)
        desc, gap_prev, started = [], None, False
        for (yy, l), t in zip(body, btxt):
            if FIELD.match(t) or re.match(r"^[A-F]?:?\d", t) and not started and "SIZE" in t:
                gap_prev = yy; continue
            if gap_prev is None: continue
            if started and yy - gap_prev > 30: break
            if CODE.match(t): break
            if t == t.upper() or re.match(r"[A-F]:\d|\d+-\d+/\d+\"", t): continue   # headings, size leftovers
            desc.append(t); started = True; gap_prev = yy
        code = h[4]
        half = 0 if x0 < width / 2 else 1
        rec = dict(name=name, pack=pk.group(1), shots=shots.group(1) if shots else "",
                   duration=(dur.group(1) + (" min" if dur.group(2).lower().startswith("min") else " s")) if dur else "",
                   weight=(re.search(r"WEIGHT\s*:\s*([\d.]+\s*kg)", blob, re.I) or [None, ""])[1],
                   unit_size=(re.search(r"UNIT SIZE\s*:\s*(.+?)(?=\s+(?:CASE SIZE|WEIGHT|ANGLE|DURATION)\s*:|$)", blob) or [None, ""])[1],
                   case_size=(re.search(r"CASE SIZE\s*:\s*([\d.]+\s*m3)", blob) or [None, ""])[1],
                   description=re.sub(r"\s+", " ", " ".join(desc)).strip()[:800], category=cats.get(half, ""),
                   pdf_page=pno, new27=new27 and code.startswith("P"))
        old = items.get(code)
        if old:
            old["new27"] = old["new27"] or rec["new27"]
            for k, v in rec.items():
                if not old.get(k) and v: old[k] = v
        else:
            items[code] = rec

rows = []
for code, r in items.items():
    bs = code.startswith("BS")
    ix = bs_index.get(code, {})
    new27 = r["new27"] or (bs and ix.get("cat") == "2027 NEW ITEMS")
    name = ix.get("name") or r["name"] if bs else r["name"]       # BS: contents index spells names out in full
    cat = r["category"] if r["category"] and "NEW ITEMS" not in r["category"] else ""
    if bs and ix.get("cat") and ix["cat"] != "2027 NEW ITEMS": cat = ix["cat"]
    kw = dict(name=name.title(), name_raw=name, brand="Bright Star Fireworks" if bs else "Winda Fireworks", sku=code,
              category=cat.title(), shots=r["shots"], duration=r["duration"], description=r["description"],
              pack=r["pack"], weight=r["weight"], unit_size=r["unit_size"], case_size=r["case_size"],
              case_price="", unit_price="", retail_price="", price="", price_note="no prices in the catalogue",
              pdf_page=r["pdf_page"], new_2027=bool(new27))
    if bs and ix.get("page"): kw["catalog_page"] = ix["page"]
    rows.append(d.row(STORE, URL, **kw))
print(f"items {len(rows)}, bright star index {len(bs_index)}, new_2027 {sum(r['new_2027'] for r in rows)}")
d.write("winda-2027", rows)
