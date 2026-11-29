"""Wolverine Fireworks (Michigan) 2020 1.4G wholesale catalogue: 'WCC-<maker item>' numbers, name with shots,
size, duration, case pack, CASE price and price each. Display (1.3G) sections are skipped."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d
URL = "http://wolverinefireworks.com/wp-content/uploads/2020/04/Web-1.4G-2020.pdf"
lines = d.pdftext(d.download(URL, "wolverine-2020.pdf")).split("\n")
ROW = re.compile(r"^\s*(WCC-[A-Z0-9][A-Z0-9#./\-]*)\s{2,}(\S.*?)\s{2,}(?:(\S+)\s{2,})?(?:(\d+)\s+)?(CS\d+|\S+)\s+([\d,]+\.\d\d)\s+([\d,]+\.\d\d)\s*$")
rows, cat = [], ""
for i, ln in enumerate(lines):
    c = re.match(r"^\s{5,}(\S.*?1\.4G.*?)\s*$", ln)
    if c and "Item" not in ln: cat = c.group(1).strip()
    m = ROW.match(ln)
    if not m: continue
    item, name, size, dur, pack, cprice, each = m.groups()
    desc = []
    for j in range(i + 1, min(len(lines), i + 7)):
        if ROW.match(lines[j]) or not lines[j].strip() or not lines[j].startswith(" " * 15): break
        desc.append(re.split(r"\s{3,}", lines[j].strip())[0])
    dtext = " ".join(desc)
    cp = re.search(r"Case Pack\s*(\d+/\d+(?:/\d+)?)", dtext)
    shots = re.search(r"(\d+)\s*Shots?\b", name, re.I)
    maker = item[4:]
    rows.append(d.row("wolverinefireworks.com-2020-1.4g-catalog", URL, name=name.strip(), sku=maker, category=cat,
                      price=each.replace(",", ""), case_price=cprice.replace(",", ""), duration=(dur + " s") if dur else "",
                      shots=shots.group(1) if shots else "", description=dtext[:600], pack=cp.group(1) if cp else pack,
                      wolverine_item=item, size=size or "", price_note="price = price each; case_price per case; 2020 wholesale"))
d.write("wolverine-2020", rows)
