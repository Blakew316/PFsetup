"""Megabanger 2026 catalogue for NFA (National Fireworks Association) web PDF (36 pp., text layer): product blocks
'NAME MB-8808' (or the name on the line(s) above the item no.), an effect description ('76 shots: ...'),
'Size: ... in', 'Packing: 1/1', 'Ctn size: 0.057 cu.m'. Up to two columns per page; when a page has item numbers in
both halves each half is a column, otherwise the column is the full page width. Category = the page heading
(500 GRAM CAKES, FOUNTAINS, ...; the '250TH ANNIVERSARY' pages are kept as that category). '2026 NEW' badges inside
a block give new_2026=True. Sub-items of assorted cases ('MB-8805A SMALL TOWN:', 'MB-8448-1:cyanine') are not rows.
Item numbers are Megabanger's own -> sku. No prices, no barcodes, no video links in this file. (The separate
doc-megabanger-2027.py reads the 2027 new-items PDF.)"""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d

URL = "https://eadn-wc04-14256058.nxedge.io/wp-content/uploads/2025/08/Megabanger_2026_Catalog_NFA_Web.pdf"
STORE = "megabangerfireworks-com-2026-nfa-catalog-pdf"
PDF = d.download(URL, "megabanger-2026-nfa.pdf")
CODE = re.compile(r"MB-[A-Z0-9]+(?:-[A-Z0-9]+)*")
KEEP_UP = {"USA", "RWB", "II", "III", "XL", "TNT", "UFO", "MB", "4TH", "250TH", "OG"}


def tcase(s):
    s = s.replace("’", "'")
    return re.sub(r"[A-Za-z0-9][A-Za-z0-9']*", lambda m: m.group(0) if m.group(0).upper() in KEEP_UP
                  else m.group(0)[0].upper() + m.group(0)[1:].lower(), s)


def is_upper(t): return t == t.upper() and re.search(r"[A-Z]", t)


rows, seen = [], set()
for pno, (width, words) in enumerate(d.bbox_pages(PDF), 1):
    if not words: continue
    lines = d.lines_of(words)
    top = [" ".join(w[4] for w in l) for y, l in lines if y < 40]
    cat = next((t for t in top if is_upper(t) and not CODE.search(t)), "")
    heads = []          # (word, anchor_x, same-line name words)
    for y, ln in lines:
        for k, w in enumerate(ln):
            if not CODE.fullmatch(w[4]): continue
            rest = " ".join(x[4] for x in ln[k + 1:] if x[0] - w[2] < 200)
            if re.match(r"[A-Z0-9'’ ]*:", rest) or ":" in w[4]: continue        # 'MB-8805A SMALL TOWN:' sub-item
            nxt = ln[k + 1] if k + 1 < len(ln) else None
            if nxt and nxt[0] - w[2] < 40 and re.search(r"[a-z]", nxt[4]) and nxt[4] != "in": continue   # in text
            run, last = [], w
            for x in reversed(ln[:k]):
                if last[0] - x[2] > 90 or re.search(r"[a-z]", x[4]) or x[4].endswith(":") or CODE.fullmatch(x[4]): break
                run.insert(0, x); last = x
            heads.append((w, run[0][0] if run else w[0], run))
    if not heads: continue
    for h, ax, run in heads:
        right = [a for g, a, _ in heads if abs(g[1] - h[1]) < 40 and a > ax + 40]
        lo, hi = ax - 5, (min(right) - 5 if right else width)
        col = [w for w in words if lo <= w[0] < hi]
        below = [g[1] for g, a, _ in heads if g[1] > h[1] + 6 and lo - 40 <= a < hi]
        y_hi = min(below) - 30 if below else 1e9
        name = re.sub(r"\s*\(\d+G\s+ASSORTED\)\s*", " ", " ".join(w[4] for w in run)).strip()
        assorted = re.search(r"\((\d+G) ASSORTED\)", " ".join(w[4] for w in run))
        if not name:
            def lead(l):                       # the contiguous words starting at the block's left edge
                out = []
                for w in l:
                    if not out and abs(w[0] - ax) > 15: continue
                    if out and w[0] - out[-1][2] > 90: break
                    out.append(w)
                return " ".join(w[4] for w in out)
            above = [(yy, lead(l)) for yy, l in d.lines_of([w for w in col if h[1] - 40 < w[1] < h[1] - 2])]
            above = [(yy, t) for yy, t in above if is_upper(t) and not re.fullmatch(r"\d+|2026|NEW|\d+ GRAM|GRAM", t)]
            if above:
                name = above[-1][1]
                if len(above) > 1 and above[-1][0] - above[-2][0] < 14: name = above[-2][1] + " " + name
        body_w = [w for w in col if h[1] - 2 <= w[1] < y_hi and not (abs(w[1] - h[1]) < 4 and w[0] <= h[0])]
        body = [" ".join(w[4] for w in l) for _, l in d.lines_of(body_w)]
        txt = " ".join(body)
        code = h[4]
        txt_nc = txt.replace(code, " ", 1)
        name = re.sub(r"\s+", " ", name).strip()
        assorted = assorted or re.search(r"\((\d+G) ASSORTED\)", name + " " + txt_nc[:40])
        name = re.sub(r"\s*\(\d+G ASSORTED\)\s*", " ", name).strip()
        size = re.search(r"Size:\s*(.+?)\s*in\b", txt_nc)
        pack = re.search(r"Packing:\s*([\d/]+)", txt_nc)
        ctn = re.search(r"Ctn size:\s*([\d.]+)\s*cu\.?m", txt_nc)
        shots = re.search(r"(\d+)\s*shots?\b", txt_nc, re.I)
        desc = re.sub(r"\s*(?:Size:.*?\bin\b|Packing:\s*[\d/]+|Ctn size:\s*[\d.]+\s*cu\.?m)\s*", " ", txt_nc)
        desc = re.sub(r"\b2026\s+NEW\b|\(\d+G ASSORTED\)|\b\d{3}\s+GRAM\b|^\s*\d{1,2}\s*$", " ", desc)
        desc = re.sub(r"\s+", " ", desc).strip(" :")
        new26 = bool(re.search(r"\b2026\s+NEW\b", " ".join(" ".join(w[4] for w in l) for _, l in
                                                            d.lines_of([w for w in words if lo <= w[0] < hi + 60 and h[1] - 40 <= w[1] < y_hi]))))
        if code in seen: continue
        seen.add(code)
        rows.append(d.row(STORE, URL, name=tcase(name), name_raw=name, brand="Megabanger", sku=code,
                          category=tcase(cat), shots=shots.group(1) if shots else "", description=desc[:800],
                          pack=pack.group(1) if pack else "", size=(size.group(1) + " in") if size else "",
                          ctn_cbm=ctn.group(1) if ctn else "", assorted=assorted.group(1) if assorted else "",
                          case_price="", unit_price="", retail_price="", price="", price_note="no prices in the catalogue",
                          pdf_page=pno, new_2026=new26))
d.write("megabanger-2026", rows)
