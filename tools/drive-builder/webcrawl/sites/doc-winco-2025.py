"""Winco Fireworks 2025 New Product Catalog (wincofireworks.com PDF): Winco item number (ME...), name, shots,
packing, case weight, size, description."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d
URL = "https://www.wincofireworks.com/wp-content/uploads/2025/09/2025-New-Product-Catalog-v2-1-21_2.pdf"
SKU = re.compile(r"(?<!\S)(ME[A-Z]{0,4}\d{3,6}[A-Z]?)(?!\S)")
SEG = re.compile(r"\S(?:.*?\S)?(?=\s{3,}|\s*$)")
CAT = re.compile(r"(?:ARTILLERY SHELLS|PRELOADED MORTARS|500 GRAM|200 GRAM|FOUNTAINS|NOVELTIES|ASSORTMENTS|FIRECRACKERS|ROCKETS|ROMAN CANDLES|SPARKLERS|SMOKE|MISSILES|PARACHUTES|SPINNERS|CAKES)[A-Z0-9 •&]*")
rows, seen = [], set()
for page in d.pdftext(d.download(URL, "winco-2025-new.pdf")).split("\f"):
    lines = page.split("\n")
    pcat = (CAT.search(page) or [""])[0] if CAT.search(page) else ""
    for i, ln in enumerate(lines):
        ms = list(SKU.finditer(ln))
        for k, m in enumerate(ms):
            x = m.start(); x_hi = ms[k + 1].start() - 4 if k + 1 < len(ms) else 10 ** 6
            seq = []
            for j in range(i + 1, min(len(lines), i + 14)):
                if SKU.search(lines[j][max(0, x - 4):x_hi]): break
                for s in SEG.finditer(lines[j]):
                    if x - 4 <= s.start() < x_hi: seq.append(s.group(0))
            blob = " ".join(seq)
            name = next((t for t in seq if not re.match(r"\d+\s*SHOTS?|PACKING|CASE LBS|SIZE|2025 NEW", t) and not CAT.fullmatch(t)), "")
            shots = re.search(r"(\d+)\s*SHOTS?\b", blob); pack = re.search(r"PACKING:\s*([\d/]+)", blob)
            lbs = re.search(r"CASE LBS:\s*([\d.]+)", blob); size = re.search(r"SIZE:\s*([\d.]+\s*x\s*[\d.]+(?:\s*x\s*[\d.]+)?)", blob)
            desc = " ".join(t for t in seq if t != name and not re.match(r"\d+\s*SHOTS?|PACKING|CASE LBS|SIZE|2025 NEW|TOTAL", t) and not CAT.fullmatch(t))
            sku = m.group(1)
            if sku in seen or not name: continue
            seen.add(sku)
            rows.append(d.row("wincofireworks.com-2025-new-product-catalog", URL, name=name.title(), brand="Winco Fireworks", sku=sku,
                              shots=shots.group(1) if shots else "", pack=pack.group(1) if pack else "", case_lbs=lbs.group(1) if lbs else "",
                              size=size.group(1) if size else "", description=desc[:600], category=pcat.title()))
d.write("winco-2025", rows)
