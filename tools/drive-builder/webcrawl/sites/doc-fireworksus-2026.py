"""Fireworks.us price list PDF (pdfs.fireworks.us/pricelist.pdf, generated October 24 2026): item code, name,
case price. Same file as doc-fireworksus-pricelist.py, read more completely: long item codes wrap onto the
lines above/below the name ('MA5-SW-' / name - $price / 'C2017ABC'), codes followed by one space only, and
names that wrap are all kept here, and brand is set from the code prefix where the prefix is unambiguous.
Codes are fireworks.us item codes = brand prefix + maker number (DM5019 = Dominator 5019), kept whole in sku.
fireworks.us sells by the case, so the price is a case price (case contents are not given in this list)."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d

URL = "https://pdfs.fireworks.us/pricelist.pdf"
STORE = "fireworks.us-pricelist-2026"
# fireworks.us code prefixes whose brand is unambiguous (checked against brand fields on fireworks.us product pages)
PREFIX_BRAND = [(r"DM", "Dominator Fireworks"), (r"BP", "Brothers Pyrotechnics"), (r"OX", "Mad Ox Fireworks"),
                (r"RA", "Raccoon Fireworks"), (r"FT(?:PL|PRO|PR)?", "Flashing Thunder"), (r"BS", "Bright Star Fireworks"),
                (r"TG", "Top Gun Fireworks"), (r"P(?=\d)", "Winda Fireworks"), (r"P-L", "Winda Fireworks"),
                (r"PP", "Pyro's Pride")]


def brand_of(sku):
    for p, b in PREFIX_BRAND:
        if re.match(p + r"(?:-?[A-Z]?-?)?\d", sku) or re.match(p + r"-", sku): return b
    return ""


text = d.pdftext(d.download(URL, "fireworksus-pricelist.pdf")).replace("\f", "\n\n")
rows, seen = [], set()
for block in re.split(r"\n\s*\n", text):
    lines = [l for l in block.split("\n") if l.strip() and "PRICE LIST" not in l]
    if not any("$" in l for l in lines): continue
    code, rest = "", []
    for l in lines:
        if l[:1].strip():                      # starts in the code column
            tok, _, tail = l.partition(" ")
            code += tok
            if tail.strip(): rest.append(tail.strip())
        else:
            rest.append(l.strip())
    m = re.fullmatch(r"(.+?)\s+-\s+\$([\d,]+\.\d\d)", " ".join(rest))
    if not m or not code or code.lower().startswith("testproduct"): continue
    name, price = m.group(1).strip(), m.group(2).replace(",", "")
    if code in seen: continue
    seen.add(code)
    shots = re.search(r"\s-\s(\d+)\s*shots?\b", name, re.I)
    rows.append(d.row(STORE, URL, name=re.sub(r"\s-\s\d+\s*shots?\b", "", name, flags=re.I).strip(),
                      brand=brand_of(code), sku=code, shots=shots.group(1) if shots else "",
                      case_price=price, unit_price="", pack="", price=price,
                      price_note="fireworks.us list price per CASE as printed (price list dated 2026-10-24; case pack not given)"))
d.write("fireworksus-2026", rows)
