"""Cutting Edge Fireworks 2023 new-items catalogue (cuttingedgefireworks.com PDF): name, item number, shots,
packing, unit size, type, performance text. One product per block; blocks are read by column with word boxes."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d
URL = "https://cuttingedgefireworks.com/wp-content/uploads/2023/08/2023_CE-Catalog-1.pdf"
text = d.pdftext(d.download(URL, "ce-2023.pdf"))
lines = text.split("\n")
HEAD = re.compile(r"(\d{7})\s*\|\s*(\d+)\s*SHOTS?", re.I)
rows, seen, cat = [], set(), ""
for i, ln in enumerate(lines):
    c = re.search(r"2023 NEW ITEMS\s{3,}(\S.*?)\s*$", ln)
    if c: cat = c.group(1).strip()
    for m in HEAD.finditer(ln):
        x = m.start()
        grab = lambda j: " ".join(s.group(0) for s in re.finditer(r"\S(?:.*?\S)?(?=\s{3,}|\s*$)", lines[j]) if abs(s.start() - x) <= 6)
        name = ""
        for j in range(i - 1, max(0, i - 4), -1):
            t = grab(j)
            if t and not re.search(r"CUTTINGEDGE|NEW ITEMS", t): name = t; break
        block = []
        for j in range(i + 1, min(len(lines), i + 16)):
            if HEAD.search(lines[j][max(0, x - 6):x + 30]): break
            t = grab(j)
            if re.search(r"CUTTINGEDGE|NEW ITEMS", t): break
            block.append(t)
        b = "\n".join(block)
        pack = re.search(r"Packing:\s*(\S+)", b); size = re.search(r"Unit Size:\s*(.+)", b); typ = re.search(r"Type:\s*(.+)", b)
        perf = b.split("PERFORMANCE", 1)[1] if "PERFORMANCE" in b else ""
        sku = m.group(1)
        if sku in seen: continue
        seen.add(sku)
        rows.append(d.row("cuttingedgefireworks.com-2023-catalog-pdf", URL, name=name.title(), brand="Cutting Edge Fireworks", sku=sku,
                          shots=m.group(2), category=cat.title(), pack=pack.group(1) if pack else "", size=size.group(1).strip() if size else "",
                          type=typ.group(1).strip() if typ else "", description=re.sub(r"\s+", " ", perf).strip()[:600]))
d.write("cuttingedge-2023", rows)
