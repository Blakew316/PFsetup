"""Red Rhino Fireworks (CDF LLC) 2026 catalogue PDF on redrhinofireworks.com: 'Alphabetical product barcodes'
pages list name / item no. / catalogue page / barcode for every item, two columns per page."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d
URL = "https://www.redrhinofireworks.com/wp-content/uploads/2026/02/RRFW-2026-catalog_WEB.pdf"
text = d.pdftext(d.download(URL, "rrfw-2026.pdf"))
# section names by catalogue page, from the index
index = re.findall(r"^\s*(\S.*?)\s*(?:\. ?){3,}\s*(\d+)(?:\s*-\s*(\d+))?\s*$", text, re.M)
pages = {}
for name, a, b in index:
    for p in range(int(a), int(b or a) + 1): pages[p] = re.sub(r"\s*\.+$", "", name).strip()
cols = {0: [], 1: []}
for width, words in d.bbox_pages(d.download(URL, "rrfw-2026.pdf")):
    flat = " ".join(w[4] for w in words)
    if "ITEM NO." not in flat or not re.search(r"\b\d{7}\b", flat) or "PAGE NO" not in flat: continue
    for c in (0, 1):
        mine = [w for w in words if (w[0] < width / 2) == (c == 0)]
        for _, ln in d.lines_of(mine):
            t = " ".join(w[4] for w in ln)
            if re.search(r"www\.redrhinofireworks|ALPHABETICAL|PRODUCT NAME|ITEM NO\.|866\.457", t): continue
            cols[c].append(t)
        cols[c].append("")
rows, seen = [], set()
for c in (0, 1):
    seq, name = cols[c], []
    for k, t in enumerate(seq):
        m = re.fullmatch(r"(\d{7})\s+(\d{1,3})", t)
        if m:
            nxt = next((x for x in seq[k + 1:k + 4] if x), "")
            code = nxt if re.fullmatch(r"\d{11,14}", nxt) else ""
            g = d.normalize_gtin(code) if code else ""
            nm = re.sub(r"(?:\b\d+\s+)?\bBARCODES\b\s*", "", " ".join(name)).strip()
            if m.group(1) not in seen and nm:
                seen.add(m.group(1))
                rows.append(d.row("redrhinofireworks.com-2026-catalog-pdf", URL, name=nm, brand="Red Rhino Fireworks",
                                  sku=m.group(1), upcs=[g] if g else [], category=pages.get(int(m.group(2)), ""),
                                  catalog_page=m.group(2), barcode_as_printed=code))
            name = []
            continue
        if not t or re.fullmatch(r"\d{11,14}", t) or re.fullmatch(r"\d{1,3}", t):
            if not t and name and False: name = []
            continue
        name.append(t)
d.write("redrhino-2026", rows)
