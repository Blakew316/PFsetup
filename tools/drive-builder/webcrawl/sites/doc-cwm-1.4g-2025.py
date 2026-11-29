"""'1.4G Consumer Fireworks Inventory' price list (Excel export posted on a Squarespace site, updated 7-18-2025,
file tag CWM; house label WPI). Brand, maker item number, name, duration, case pack, selling price (per case pack
as listed). Publisher name is not printed in the document."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d
URL = "https://static1.squarespace.com/static/5bf4406d0dbda3ebca785825/t/687a9139bbbc3d70858c42b1/1752863034748/1.4G+Products+List++June+2025+-+Updated+18+July+2025_CWM.pdf"
lines = d.pdftext(d.download(URL, "sq-cwm-1.4g-2025.pdf")).split("\n")
ROW = re.compile(r"^\s{2,14}([A-Za-z][A-Za-z0-9 .&'’/-]{1,22}?)\s{2,}([A-Z0-9#][A-Z0-9#.\-/]{2,14})\s{2,}")
SEG = re.compile(r"\S(?:.*?\S)?(?=\s{2,}|\s*$)")
rows, seen, cat = [], set(), ""
for i, ln in enumerate(lines):
    s = ln.strip()
    if re.fullmatch(r"[A-Z0-9 &\"'/.-]{4,40}(?:\s{3,}Purple highlight items in stock)?", s) and not ROW.match(ln):
        cat = re.sub(r"\s{3,}Purple.*", "", s)
    m = ROW.match(ln)
    if not m or m.group(1) in ("Item No.",): continue
    brand, sku = m.group(1).strip(), m.group(2)
    rest = ln[m.end():]
    segs = [(x.start() + m.end(), x.group(0)) for x in SEG.finditer(rest)]
    name = segs[0][1] if segs and not re.fullmatch(r"\d+s|\d+/\d+.*|\$\d.*|Out of Stock", segs[0][1]) else ""
    if not name or name.endswith(("Gram", "-")):
        x0 = m.end(2)
        near = [(abs(j - i), t.group(0)) for j in range(max(0, i - 2), min(len(lines), i + 3)) if j != i and not ROW.match(lines[j])
                for t in SEG.finditer(lines[j]) if x0 < t.start() <= x0 + 26]
        near.sort()
        up = [t.group(0) for t in SEG.finditer(lines[i - 1]) if x0 < t.start() <= x0 + 26] if i and not ROW.match(lines[i - 1]) else []
        dn = [t.group(0) for t in SEG.finditer(lines[i + 1]) if x0 < t.start() <= x0 + 26] if i + 1 < len(lines) and not ROW.match(lines[i + 1]) else []
        if not name and up: name = up[0] + (" " + dn[0] if dn and len(dn[0]) < 20 else "")
        elif not name and near: name = near[0][1]
        elif name and near: name = name + " " + near[0][1]
    dur = re.search(r"\b(\d+)s(?: each)?\b", rest)
    pack = re.search(r"(?<![\w/])(\d+/\d+(?:/\d+)?)(?![\w/])", rest)
    price = re.search(r"\$\s*([\d,]+(?:\.\d\d)?)", rest)
    shots = re.search(r"(\d+)\s*(?:Shot|'S\b|’S\b)", name, re.I)
    key = (brand, sku)
    if key in seen: continue
    seen.add(key)
    rows.append(d.row("squarespace-1.4g-products-list-2025-cwm", URL, name=name, brand=brand, sku=sku, category=" ".join(w.capitalize() for w in cat.split()),
                      price=price.group(1).replace(",", "") if price else "", duration=(dur.group(1) + " s") if dur else "",
                      shots=shots.group(1) if shots else "", pack=pack.group(1) if pack else "",
                      stock_note="Out of Stock" if "Out of Stock" in rest else "",
                      price_note="selling price per case pack as listed (wholesale)"))
d.write("cwm-1.4g-2025", rows)
