"""North Central Industries (Great Grizzly) 2023 Indiana demo-night shoot list: name, brand, pack, shots,
duration and suggested RETAIL price per item. No item numbers or barcodes."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d
URL = "https://cdn.zephyrcms.com/b8a798f4-b5d4-4b86-9542-4802af1391c4/-/inline/no/2023-indiana-demo-night-shoot-list-web.pdf"
lines = d.pdftext(d.download(URL, "zephyr-2023-indiana-demo.pdf")).split("\n")
NUM = re.compile(r"^(\d{1,3})\s{3,}")
SEG = re.compile(r"\S(?:.*?\S)?(?=\s{2,}|\s*$)")
idx = [i for i, l in enumerate(lines) if NUM.match(l)]
rows, cat = [], ""
cats = {}
for i, l in enumerate(lines):
    s = l.strip()
    if re.fullmatch(r"[A-Z0-9 &'.\-]+(?: CONT\.)?", s) and len(l) - len(l.lstrip()) > 50 and len(s) > 3:
        cats[i] = s.replace(" CONT.", "")
for n, i in enumerate(idx):
    lo = (idx[n - 1] + i) // 2 + 1 if n else max(0, i - 4)
    hi = (i + idx[n + 1]) // 2 + 1 if n + 1 < len(idx) else min(len(lines), i + 5)
    cat = next((cats[k] for k in sorted(cats, reverse=True) if k < i), cat)
    namecol = []
    for j in range(lo, hi):
        if j in cats or re.search(r"(?i)distribution:|product name|north central|\bimage\b|greatgrizzly\.com", lines[j]): continue
        for m in SEG.finditer(lines[j]):
            if 15 <= m.start() < 50: namecol.append((j, m.group(0)))
    brand = ""
    after = [t for j, t in namecol if j > i]
    if after: brand = after[-1]
    name = " ".join(t for j, t in namecol if t != brand or j <= i)
    main = lines[i]
    price = re.search(r"\$\s*([\d,]+\.\d\d)", main)
    dur = re.search(r"\b(\d{1,2}:\d\d)\b", main)
    toks = [m.group(0) for m in SEG.finditer(main) if 46 <= m.start() < 75 and re.fullmatch(r"[\d/\-]+|N/A", m.group(0))]
    pack = toks[0] if toks else ""
    shots = toks[1] if len(toks) > 1 and re.fullmatch(r"\d+(?:/\d+)?", toks[1]) else ""
    rows.append(d.row("greatgrizzly.com-2023-indiana-demo-list", URL, name=name.title(), brand=brand.title(), category=cat.title(),
                      price=price.group(1).replace(",", "") if price else "", shots=shots, duration=dur.group(1) if dur else "",
                      pack=pack, price_note="suggested retail per item as printed on the demo list", demo_no=NUM.match(main).group(1)))
d.write("nci-indiana-demo-2023", rows)
