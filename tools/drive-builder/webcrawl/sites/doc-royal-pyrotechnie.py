"""Royal Pyrotechnie (Quebec) consumer catalogues 2026, 2023, 2021: '<item> • UPC : <code> • C/S : <case>' per product.
Price printed with superscript cents ('275' = 2.75), CAD, unit price (the catalogue says prices are per unit)."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d
DOCS = [("2026", "https://royalpyrotechnie.com/wp-content/uploads/2026/06/Catalogue-Royal-Pyrotechnie-2026-LowRes.pdf", "royal-2026.pdf"),
        ("2023", "https://royalpyrotechnie.com/wp-content/uploads/2023/02/Catalogue-Royal-Pyrotechnie-2023.pdf", "royal-2023.pdf"),
        ("2021", "https://royalpyrotechnie.com/wp-content/uploads/2021/02/Catalogue-Royal-Pyrotechnie-2021-LowRes-SPREAD.pdf", "royal-2021.pdf")]
CODE = re.compile(r"(\d{5})\s*•\s*UPC\s*:\s*(\d{12,13})\s*•\s*C/S\s*:?\s*(\d*)")
SEG = re.compile(r"\S(?:.*?\S)?(?=\s{2,}|\s*$)")
def segs(line):
    return [(m.start(), m.group(0)) for m in SEG.finditer(line)]
for year, url, fn in DOCS:
    lines = d.pdftext(d.download(url, fn)).split("\n")
    rows, seen = [], set()
    for i, ln in enumerate(lines):
        for m in CODE.finditer(ln):
            c = m.start(); sku, upc, cs = m.groups()
            above = []
            for j in range(i - 1, max(0, i - 16), -1):
                if CODE.search(lines[j][max(0, c - 6):c + 60]): break
                above.insert(0, (j, [(x, s) for x, s in segs(lines[j]) if c - 6 <= x <= c + 75]))
            name_parts, price = [], ""
            started = False
            for j, ss in above:
                left = [s for x, s in ss if x <= c + 6]
                if not left:
                    if started: pass
                    continue
                s = left[0]
                if re.fullmatch(r"[A-ZÀ-Ü0-9'’&!.\- ]+", s) and re.search(r"[A-Z]", s) and len(name_parts) < 4 and not (started and not name_parts):
                    name_parts.append(s); started = True
                    for x, t in ss:
                        if x > c + 20 and re.fullmatch(r"\d{3,5}", t): price = f"{int(t[:-2])}.{t[-2:]}"
                elif name_parts:
                    break
            eng = ""
            for j, ss in above:
                for x, s in ss:
                    if x <= c + 6 and re.match(r"(?i)\d*\s*shots? of |fountain of|\d+ shots|(?:crackling|whistl|smoke|spinning)", s): eng = s
            after = " ".join(s for k in range(i + 1, min(len(lines), i + 8)) for x, s in segs(lines[k]) if c - 6 <= x <= c + 70 and not CODE.search(s))
            shots = re.search(r"(\d+)\s*shots?\b", after, re.I); dur = re.search(r"(\d+)\s*sec", after)
            g = d.normalize_gtin(upc)
            if sku in seen: continue
            seen.add(sku)
            rows.append(d.row(f"royalpyrotechnie.com-catalogue-{year}", url, name=" ".join(name_parts).title(), brand="Royal Pyrotechnie",
                              sku=sku, upcs=[g] if g else [], price=price, currency="CAD", shots=shots.group(1) if shots else "",
                              duration=(dur.group(1) + " s") if dur else "", description=eng[:600], case_pack=cs,
                              price_note="unit retail price, CAD, as printed (superscript cents)" if price else ""))
    d.write(f"royal-{year}", rows)
