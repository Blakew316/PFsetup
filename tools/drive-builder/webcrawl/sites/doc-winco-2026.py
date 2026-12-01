"""Winco Fireworks catalogues on wincofireworks.com (same layout family as doc-winco-2025.py's 2025 New Product
Catalog), two documents written to one jsonl with separate store labels:
  * 2026 New Product Catalog (16 pp.)                   -> store wincofireworks.com-2026-new-product-catalog
  * 2025 FULL Product Catalog (104 pp.; TOC of sections) -> store wincofireworks.com-2025-full-catalog
Read from word boxes: an item number (ME..., MEBC..., FNBC..., ARBC..., MELC-W5250, MEPS-...) standing alone at the
head of a block, followed by the capitalised name and a '36 BREAKS' / '757 SHOTS TOTAL' line; the block runs right
to the next item number on that row (or the page edge) and down to the next item number below; it carries the
effect text, 'PACKING: 3/24', 'CASE LBS: 53 lbs', 'SIZE: 26 x 14 x 5.5'. Category: the 2025 FULL catalogue's TOC
section of the printed page ('NEW FOR 2025' pages: the section label printed beside the item, when there is one);
the 2026 New catalogue has none. new_2025 / new_2026 flag the 'NEW FOR 2025' section / every 2026-new item.
Winco item numbers are the numbers printed on Winco's goods -> sku (as in doc-winco-2025.py). No prices."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re, collections; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d

DOCS = [("https://www.wincofireworks.com/wp-content/uploads/2026/01/2026-New-Product-Catalog-1-26-1.pdf",
         "winco-2026-new.pdf", "wincofireworks.com-2026-new-product-catalog", "2026"),
        ("https://www.wincofireworks.com/wp-content/uploads/2025/09/2025-FULL-Winco-Catalog-2-25.pdf",
         "winco-2025-full.pdf", "wincofireworks.com-2025-full-catalog", "2025")]
CODE = re.compile(r"[A-Z]{2,6}\d?-?[A-Z]?\d{3,6}[A-Z]{0,2}(?:-\d{1,2})?")
FIELD = re.compile(r"(PACKING|CASE LBS|SIZE)\s*:", re.I)
KEEP_UP = {"USA", "XL", "II", "III", "TNT", "UFO", "HOA", "RWB", "OG", "MVP"}


def tcase(s):
    s = s.replace("’", "'").replace("”", '"')
    return re.sub(r"[A-Za-z][A-Za-z']*", lambda m: m.group(0) if m.group(0).upper() in KEEP_UP
                  else m.group(0)[0].upper() + m.group(0)[1:].lower(), s)


def norm(s): return re.sub(r"[^A-Z0-9]", "", s.upper())


rows = []
for url, fname, store, year in DOCS:
    pdf = d.download(url, fname)
    text_pages = d.pdftext(pdf).split("\f")
    toc = [(m.group(1).strip(), int(m.group(2))) for m in
           re.finditer(r"^\s*(\S.*?)\s*\.{5,}\s*(\d+)\s*$", text_pages[1] + text_pages[2] + text_pages[0], re.M)]
    toc.sort(key=lambda t: t[1])
    toc_names = {norm(n): n for n, _ in toc if "NEW FOR" not in n}
    # printed page number = pdf page + offset (most common over pages whose last short number line is a page no.)
    offs = collections.Counter()
    for i, t in enumerate(text_pages, 1):
        nums = re.findall(r"^\s*(\d{1,3})\s*$", t, re.M)
        if nums: offs[int(nums[0]) - i] += 1
    off = offs.most_common(1)[0][0] if offs else 0

    def section(printed):
        sec = [n for n, p in toc if p <= printed]
        return sec[-1] if sec else ""

    seen = set()
    for pno, (width, words) in enumerate(d.bbox_pages(pdf), 1):
        lines = d.lines_of(words)
        heads = []
        for i, (y, ln) in enumerate(lines):
            for k, w in enumerate(ln):
                if not CODE.fullmatch(w[4]): continue
                nxt_line = next(((yy, l) for yy, l in lines[i + 1:i + 3] if any(abs(x[0] - w[0]) < 8 for x in l)), None)
                if not nxt_line: continue
                nm = [x for x in nxt_line[1] if abs(x[0] - w[0]) < 8 or x[0] > w[0]]
                if not nm or not re.search(r"[A-Z0-9]", nm[0][4]) or nm[0][4] != nm[0][4].upper(): continue
                heads.append(w)
        for h in heads:
            same_row = sorted([g for g in heads if abs(g[1] - h[1]) < 20], key=lambda g: g[0])
            i = same_row.index(h)
            x_lo = h[0] - 40 if i == 0 else h[0] - 6
            x_hi = same_row[i + 1][0] - 6 if i + 1 < len(same_row) else width
            below = [g[1] for g in heads if g[1] > h[1] + 20 and g[0] < x_hi and g[0] >= x_lo - 40]
            y_hi = min(below) - 4 if below else 1e9
            mine = [w for w in words if x_lo <= w[0] < x_hi and h[1] - 2 <= w[1] < y_hi]
            blines = [" ".join(w[4] for w in l) for _, l in d.lines_of(mine)]
            # the item number's own line may carry a side label ('ROCKETS'); the name is the next line in its column
            # ('PACKING:' sits a few points lower than its value, which is printed on the name line)
            name_ws0 = next((l for yy, l in d.lines_of(mine) if h[1] + 4 < yy < h[1] + 30 and any(abs(x[0] - h[0]) < 8 for x in l)), [])
            name_ws = [x for x in name_ws0 if x[0] >= h[0] - 8 and "PACKING" not in x[4] and not x[4].startswith("/")]
            split_pk = next((x[4] for x in name_ws0 if re.fullmatch(r"/[\d/]+", x[4])), "")   # 'PACKING:4' + '/1' 
            pk_tok = next((x[4] for x in name_ws if re.fullmatch(r"\d+/\d+(?:/\d+)*", x[4]) and x[0] > h[0] + 60), "")
            name_l = " ".join(x[4] for x in name_ws if not (pk_tok and x[4] == pk_tok and x[0] > h[0] + 60))
            blob = " ".join(blines)
            code = h[4]
            if code in seen: continue
            seen.add(code)
            label = next((toc_names[norm(t)] for t in blines if norm(t) in toc_names), "")
            amt = re.search(r"(\d+)\s*(SHOTS?|BREAKS?)\b(?:\s*TOTAL)?", blob)
            shots = re.search(r"(\d+)\s*SHOTS?\b", blob, re.I)
            breaks = re.search(r"(\d+)\s*BREAKS?\b", blob, re.I)
            pack = re.search(r"PACKING:\s*(\d+\s*/\s*[\d/]+)", blob) or (re.match(r"(.+)", pk_tok) if pk_tok else None)
            if not pack and split_pk and re.search(r"PACKING:(\d+)\b", blob):
                pack = re.match(r"(.+)", re.search(r"PACKING:(\d+)\b", blob).group(1) + split_pk)
            lbs = re.search(r"CASE LBS:\s*([\d.]+)", blob)
            size = re.search(r"SIZE:\s*([\d.]+\s*x\s*[\d.]+(?:\s*x\s*[\d.]+)?)", blob)
            desc = [t for t in blines[1:] if t != name_l and not FIELD.search(t) and re.search(r"[a-z]", t)
                    and not re.fullmatch(r"\d+\s*(?:SHOTS?|BREAKS?).*", t)]
            printed = pno + off
            sec = section(printed)
            new = year == "2026" or "NEW FOR" in sec.upper()
            cat = label or ("" if "NEW FOR" in sec.upper() else sec)
            name = re.sub(r"\s+", " ", name_l).strip()
            if re.match(r"[\d.]+\s*X\s*[\d.]", name): name = ""          # a size line, not a name
            kw = dict(name=tcase(name), name_raw=name, brand="Winco Fireworks", sku=code,
                      category=tcase(cat), shots=shots.group(1) if shots else "",
                      breaks=breaks.group(1) if breaks else "", pack=pack.group(1) if pack else "",
                      case_lbs=lbs.group(1) if lbs else "", size=size.group(1) if size else "",
                      description=re.sub(r"\s+", " ", " ".join(desc)).strip()[:800],
                      case_price="", unit_price="", retail_price="", price="", price_note="no prices in the catalogue",
                      pdf_page=pno, catalog_page=printed)
            kw["new_" + year] = new
            if re.search(r"FULL COLOR CASE", blob): kw["full_color_case"] = True
            rows.append(d.row(store, url, **kw))
    print(store, sum(1 for r in rows if r["store"] == store), "toc sections", len(toc), "page offset", off)
d.write("winco-2026", rows)
