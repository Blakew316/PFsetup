"""Shogun Fireworks (Shogun Vulcan, Hong Kong / Liuyang) 2027 catalogue Vol.35, 'CATA-REV2' PDF on shogunvulcan.com
(300 small pages: 2027 new items printed pp. 1-13, products to p. 266, then alphabetical and numerical indexes).
  * The Numerical Index (item no., name, printed page) is the master list: one row per item number.
  * Product pages (word boxes): each item number printed alone on its line heads a block (one or two per page, side
    by side or stacked); the block holds SIZE, SHOTS, PACKING, CBM, GROSS WT, NEC, EX/FC no., PERFORMANCE text and
    the barcode digits ('6 80149 05723 5'; several when a 6s and a 12/6s pack are printed). Sub-items printed as
    'LBMJ40 – BROCADE MANIA' inside an assortment page are not blocks of their own; the assortment's display-carton
    data stays with the assortment. 'VIEW VIDEO!' is a QR code (decoded with pyzbar from a 150 dpi render): it
    links to an MP4 on shogunvulcan.com, not YouTube, so it goes to video_url and `video` stays empty.
  * Category = the CONTENTS section of the item's printed page; items on printed pp. 1-13 are new_2027=True.
The user_uploads.py reader parses a locally uploaded 'shogun.pdf' (not this URL, file not available here to
compare), so this reader is kept separate. Item numbers are Shogun's own -> sku. No prices."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re, subprocess, tempfile, glob; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d

URL = "https://www.shogunvulcan.com/storage/media/Download/2027%20SHOGUN%20CATA-REV2.pdf"
STORE = "shogunvulcan.com-2027-catalog-vol35-rev2-pdf"
PDF = d.download(URL, "shogun-2027-rev2.pdf")
DPI = 150
UPC = re.compile(r"(?<!\d)(\d)\s+(\d{5})\s+(\d{5})\s+(\d)(?!\d)")
KEEP_UP = {"USA", "II", "III", "IV", "XL", "XXL", "TNT", "UFO", "NO.1", "AK", "MVP", "OMG", "FOMO", "R/W/B", "BBQ", "DJ"}


def tcase(s):
    return re.sub(r"[A-Za-z][A-Za-z.']*", lambda m: m.group(0) if m.group(0).upper() in KEEP_UP else m.group(0).capitalize(), s)


full = d.pdftext(PDF)
pages_txt = full.split("\f")
# ---- contents: section -> printed page range
contents = []
for name, a, b in re.findall(r"^(\S.*?)\s*(?:-\s*){3,}\s*P\.?(\d{3})-(\d{3})\s*$", pages_txt[4], re.M):
    contents.append((name.strip(" -").strip(), int(a), int(b)))


def section(pg):
    hits = [n for n, a, b in contents if a <= pg <= b and "NEW ITEMS" not in n]
    return hits[0] if hits else ""


# ---- numerical index
index = {}
for t in pages_txt:
    if "Numerical Index" not in t: continue
    for ln in t.split("\n"):
        m = re.match(r"^\s*(\S+?)(\s*\((?:NH|S)\))?\s{2,}(.+?)\s{2,}P\.?\s*(\d+)\s*$", ln)
        if m and m.group(1) not in index:
            index[m.group(1)] = dict(suffix=(m.group(2) or "").strip(), name=m.group(3).strip(), page=int(m.group(4)))

# ---- QR codes (video links) per pdf page, in points
qr = {}
with tempfile.TemporaryDirectory() as td:
    subprocess.run(["pdftoppm", "-r", str(DPI), "-l", "266", "-png", str(PDF), f"{td}/p"], check=True)
    from pyzbar import pyzbar
    from PIL import Image
    for f in sorted(glob.glob(f"{td}/p-*.png")):
        pno = int(re.search(r"-(\d+)\.png$", f).group(1))
        for c in pyzbar.decode(Image.open(f)):
            if c.type != "QRCODE": continue
            k = 72 / DPI
            qr.setdefault(pno, []).append(((c.rect.left + c.rect.width / 2) * k, (c.rect.top + c.rect.height / 2) * k,
                                           c.data.decode("utf-8", "replace")))

# ---- product blocks
blocks = {}
for pno, (width, words) in enumerate(d.bbox_pages(PDF), 1):
    if pno > 274 or not words: continue
    lines = d.lines_of(words)
    heads = []
    for y, ln in lines:
        for k, w in enumerate(ln):
            if w[4] not in index: continue
            nxt = ln[k + 1] if k + 1 < len(ln) else None
            if nxt and nxt[0] - w[2] < 20 and not re.fullmatch(r"\((?:NH|S)\)", nxt[4]): continue   # 'LBMJ40 – NAME'
            heads.append(w)
    for h in heads:
        same_row = sorted([g for g in heads if abs(g[1] - h[1]) < 8], key=lambda g: g[0])
        i = same_row.index(h)
        x_lo = 0 if i == 0 else h[0] - 6
        x_hi = same_row[i + 1][0] - 6 if i + 1 < len(same_row) else width
        below = [g[1] for g in heads if g[1] > h[1] + 8 and g[0] < x_hi and g[0] >= x_lo - 6]
        y_hi = min(below) - 4 if below else 1e9
        mine = [w for w in words if x_lo <= w[0] < x_hi and h[1] - 2 <= w[1] < y_hi]
        txt = "\n".join(" ".join(w[4] for w in l) for _, l in d.lines_of(mine))
        ups = []
        for m in UPC.finditer(txt):
            g = d.normalize_gtin("".join(m.groups()))
            if g and g not in ups: ups.append(g)
        f = lambda pat: (re.search(pat, txt) or [None, ""])[1].strip()
        perf = re.search(r"PERFORMANCE\s*\n(.*?)(?=\n(?:VIEW VIDEO|Display Carton|ANY OF THESE|[A-Z]{2,}[\w-]* –|\d\s+\d{5})|\Z)", txt, re.S)
        vids = [u for x, y, u in qr.get(pno, []) if x_lo <= x < x_hi and h[1] <= y < y_hi]
        printed = re.findall(r"^\s*P\.(\d+)\s*$", pages_txt[pno - 1], re.M)
        blocks.setdefault(h[4], []).append(dict(pdf_page=pno, printed_page=int(printed[-1]) if printed else "",
                                     size=f(r"SIZE:\s*(.+)"), shots=f(r"SHOTS:\s*(\d[\d,]*(?:\s*[×x]\s*\d+)?)").replace(",", ""),
                                     pack=f(r"PACKING:\s*([\d/]+(?:\s*[×x]\s*\d+)?)"), cbm=f(r"CBM:\s*([\d.]+)"),
                                     gross_wt=f(r"GROSS WT:\s*([\d.]+\s*kg)"), nec=f(r"NEC:\s*([\d.]+\s*g)"),
                                     ex_no=f(r"EX No\.?:\s*(\S+)"), fc_no=f(r"FC No\.?:\s*(\S+)"),
                                     desc=re.sub(r"\s+", " ", perf.group(1)).strip() if perf else "", upcs=ups,
                                     video_url=vids[0] if vids else ""))

rows = []
for code, ix in index.items():
    cands = blocks.get(code, [])
    # an item number can also be printed on another page (assortment contents, legend): prefer the block on the
    # item's own printed page, then one with packing
    b = (next((c for c in cands if c["printed_page"] == ix["page"]), None) or next((c for c in cands if c["pack"]), None)
         or (cands[0] if cands else {}))
    shots = b.get("shots", "")
    kw = dict(name=tcase(ix["name"]), name_raw=ix["name"], brand="Shogun Fireworks", sku=code, upcs=b.get("upcs", []),
              category=section(ix["page"]).title(), shots=re.sub(r"\s*[×x]\s*", " x ", shots),
              description=b.get("desc", "")[:800], pack=b.get("pack", ""), size=b.get("size", ""), cbm=b.get("cbm", ""),
              gross_weight=b.get("gross_wt", ""), nec=b.get("nec", ""), ex_number=b.get("ex_no", ""),
              video_url=b.get("video_url", ""), catalog_page=ix["page"], pdf_page=b.get("pdf_page", ""),
              case_price="", unit_price="", retail_price="", price="", price_note="no prices in the catalogue",
              new_2027=ix["page"] <= 13)
    if ix["suffix"]: kw["code_suffix"] = ix["suffix"]
    if b.get("fc_no"): kw["fc_number"] = b["fc_no"]
    rows.append(d.row(STORE, URL, **kw))
print(f"index {len(index)}, product blocks {len(blocks)}, joined {sum(1 for c in index if c in blocks)}, "
      f"qr pages {len(qr)}, contents sections {len(contents)}")
d.write("shogun-2027", rows)
