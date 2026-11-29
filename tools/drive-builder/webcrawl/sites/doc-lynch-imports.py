"""Lynch Imports (Indiana) catalogues, 1.4G consumer sections only (display 1.3G items skipped):
2020 printed catalogue and the July 9 2026 catalogue. Item #, name (from 'N shot NAME - effects'),
duration, type, case pack, CASE price."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d
DOCS = [("2026", "https://lynchimportsllc.com/wp-content/uploads/2026/07/Lynch-Imports-Catalog-July-9-2026.pdf", "lynch-2026.pdf",
         r"1\.4g Consumer Products"),
        ("2020", "https://lynchimportsllc.com/wp-content/uploads/2020/02/Lynch-2020-Catalog-from-printer.pdf", "lynch-2020.pdf",
         r"1\.4G CONSUMER CAKES")]
ANCH = re.compile(r"^\s*(?:(\d[\d\-]*s)\s+)?([A-Z]{1,6}[A-Z0-9\-]*\d[A-Z0-9\-]*)\s+(?:(\d+g|\d+mm|\d+\"|[IVX]+)\s+)?(.*?)\s*(?:NEW!\s+)?(\d+/\d+(?:/\d+)?)\s+\$?(\d[\d,]*(?:\.\d\d)?)\s*$")
for year, url, fn, start in DOCS:
    text = d.pdftext(d.download(url, fn))
    m0 = re.search(start, text)
    lines = text[m0.start():].split("\n")
    stop = lambda l: bool(re.search(r"(?i)duration\s+item #|^\s*1\.4G? [A-Z ]+$|^\s*\d{1,3}\s*$", l))
    blocks = d.anchor_blocks(lines, lambda l: bool(ANCH.match(l)), stop, reach=3)
    rows, seen = [], set()
    for a, idxs in blocks:
        m = ANCH.match(lines[a])
        dur, item, typ, inline, pack, price = m.groups()
        x = lines[a].find(item) + len(item) + (len(typ) + 3 if typ else 2)
        text_ = " ".join(re.sub(r"\s{2,}", " ", lines[i][x - 2:]).replace(pack, "").replace("$" + price, "").strip()
                         if i != a else inline for i in idxs)
        text_ = re.sub(r"\s+", " ", text_).strip()
        nm = re.match(r"(?:JUMBO\s+)?(\d+)\s*shot\s+(.+?)\s+[-–]\s+(.*)", text_, re.I)
        if nm: shots, name, desc = nm.groups()
        else:
            shots = ""; parts = re.split(r"\s+[-–]\s+", text_, maxsplit=1); name = parts[0]; desc = parts[1] if len(parts) > 1 else ""
        if "Pkg." in name: name = name.split(" Price ")[-1].strip()
        if item in seen: continue
        seen.add(item)
        rows.append(d.row(f"lynchimportsllc.com-{year}-catalog", url, name=name.strip(), sku=item, shots=shots,
                          duration=dur or "", description=desc[:600], price=price.replace(",", ""), pack=pack, type=typ or "",
                          category="1.4G consumer", price_note="wholesale CASE price"))
    d.write(f"lynch-{year}", rows)
