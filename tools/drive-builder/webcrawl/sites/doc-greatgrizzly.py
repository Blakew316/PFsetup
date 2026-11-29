"""NCI / Great Grizzly / Fire Factory new-item catalogues (cdn.zephyrcms.com PDFs, 2019, 2022, 2023).
Item number, name (uppercase heading in the same column), shots from the name, packing. No UPCs or prices printed."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d
DOCS = [("2022-new", "https://cdn.zephyrcms.com/b19745ed-b08d-41bb-97d4-4ca6283b1cd6/-/inline/yes/2022-new-items-catalog-web-optimized-2.pdf", "zephyr-2022-new.pdf"),
        ("2023-featured", "https://cdn.zephyrcms.com/03c6fa0c-afbd-41cc-a5f5-b5b46b0956c4/-/inline/no/2023-featured-items-catalog-web.pdf", "zephyr-2023-featured.pdf"),
        ("2019-new", "https://cdn.zephyrcms.com/120d3175-bf23-4e63-bd96-f6271c8be739/-/inline/yes/new-items-catalog-final-proof-2.27.19%20for%20web.pdf", "zephyr-2019-new.pdf"),
        ("2018-full", "https://cdn.zephyrcms.com/f5e28987-299d-4c4b-b8ff-2b601e573f9a/-/inline/yes/2018-full-catalog-web-version.pdf", "zephyr-2018-full.pdf"),
        ("2020-full", "https://cdn.zephyrcms.com/28915b79-2d4b-49c7-9412-7a231fb2027f/-/inline/yes/2020-gg-product-catalog-web.pdf", "zephyr-2020-gg.pdf"),
        ("2019-firefactory", "https://cdn.zephyrcms.com/098d19e9-b8ad-467d-b086-f867e0382687/-/inline/yes/ff-catalog-final-artwork-2.22.19%20for%20web.pdf", "zephyr-2019-ff.pdf")]
ITEM = re.compile(r"(?i)item\s*(?:no\.?|number)\s*:?\s*(\d{3,5}[A-Z]?)")
SEG = re.compile(r"\S(?:.*?\S)?(?=\s{3,}|\s*$)")
CATWORDS = re.compile(r"(?i)\bGRAM\b|CAKES?$|WWW|CALL US|FOUNTAINS?$|ARTILLERY$|NOVELT|ROCKETS?$|ASSORTMENTS?$|FIRECRACKERS?$|^NEW\b|CANDLES?$|REPEATERS?$|PACKING|HEIGHT|ITEM")
for tag, url, fn in DOCS:
    lines = d.pdftext(d.download(url, fn)).split("\n")
    rows, seen = [], set()
    for i, ln in enumerate(lines):
        for m in ITEM.finditer(ln):
            c = m.start(); sku = m.group(1)
            best = None
            for j in list(range(i - 1, max(0, i - 14), -1)) + list(range(i + 1, min(len(lines), i + 6))):
                if j < i and ITEM.search(lines[j][max(0, c - 40):c + 40]): break
                if j > i and ITEM.search(lines[j][max(0, c - 40):c + 40]): break
                for s in SEG.finditer(lines[j]):
                    t = s.group(0)
                    dx = abs(s.start() - c)
                    if dx > 75 or len(t) < 3 or len(t) > 48 or CATWORDS.search(t): continue
                    caps = re.fullmatch(r"[A-Z0-9][A-Z0-9 '’&!.,#:/\"()-]+", t) and re.search(r"[A-Z]{3}", t)
                    titled = re.fullmatch(r"(?:[A-Z0-9][\w'’&!#:/\"-]*\s?){1,7}", t) and not t.endswith(".")
                    if not (caps or titled): continue
                    if (j > i) and not caps: continue
                    score = abs(j - i) * 3 + dx / 12 + (0 if caps else 4) + (1 if j > i else 0)
                    if best is None or score < best[0]: best = (score, t)
            name = best[1] if best else ""
            # grid pages: the name sits directly above 'item no.' in the same column (1-2 lines)
            grid = []
            for j in (i - 1, i - 2):
                hit = [x.group(0) for x in SEG.finditer(lines[j]) if abs(x.start() - c) <= 2] if j >= 0 else []
                if not hit or ITEM.search(hit[0]) or len(hit[0]) > 40: break
                grid.insert(0, hit[0])
            if grid and len(ln.strip()) and len(SEG.findall(ln)) >= 3: name = " ".join(grid)
            tail = ln[m.end():m.end() + 90]
            pack = re.search(r"(?i)packing:?\s*(\d+\s*-\s*\d*)", tail) or re.search(r"(?i)packing:?\s*(\d+\s*-\s*\d*)", " ".join(lines[i:i + 3]))
            if re.match(r"(?i)(page|depth|height|width|packing)\b", name.strip()): name = ""
            if name.strip().upper() in {"THIS", "THESE", "PAGE", "SELECTION", "QUALITY", "PREMIUM", "NEW", "NOW AVAILABLE IN BULK", "BFR"}: name = ""
            shots = re.search(r"(?i)(\d+)\s*SHOTS?\b", name)
            if sku in seen: continue
            seen.add(sku)
            rows.append(d.row(f"greatgrizzly.com-catalog-{tag}", url, name=re.sub(r"[A-Za-z]+(?:['’][A-Za-z]+)?", lambda w: w.group(0)[0].upper() + w.group(0)[1:].lower(), name).strip(" -"), brand="Great Grizzly / Fire Factory (NCI)",
                              sku=sku, shots=shots.group(1) if shots else "", pack=pack.group(1).replace(" ", "") if pack else ""))
    d.write(f"greatgrizzly-{tag}", rows)
