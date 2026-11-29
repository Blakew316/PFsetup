"""Kellner's Fireworks (kellfire.com, Wesley PA) 2025 / 2026 consumer 1.4G wholesale price lists (run with the year): Kellner's item #, name,
description, case pack, CASE price and package price (FOB Wesley PA)."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d
DOCS = {"2025": ("https://www.kellfire.com/sites/default/files/2025-05/2025CONSUMERPRICELISTwebsite_a.pdf", "kellfire-2025.pdf"),
        "2026": ("https://www.kellfire.com/sites/default/files/2026-02/2026CONSUMERPRICELISTwebsite_a.pdf", "kellfire-2026.pdf")}
YEAR = sys.argv[1] if len(sys.argv) > 1 else "2025"
URL, FN = DOCS[YEAR]
lines = d.pdftext(d.download(URL, FN)).split("\n")
PRICE = re.compile(r"\$\s?([\d,]+\.\d\d)")
HDR = re.compile(r"(?i)ITEM (?:#|NO\.)\s+PICTURE\s+NAME")
is_cat = lambda l: not HDR.search(l) and bool(re.fullmatch(r"\s*[A-Z][A-Z0-9 &'/.,()\-]{2,40}(?:\s{3,}\S.*)?", l)) and not PRICE.search(l) and not re.match(r"\s*\d{4}\b", l) and (len(l) - len(l.lstrip()) < 3)
stop = lambda l: bool(HDR.search(l) or is_cat(l) or re.fullmatch(r"\s*\d{1,3}\s*", l) or "\f" in l)
anchor = lambda l: len(PRICE.findall(l)) >= 1 and not HDR.search(l)
blocks = d.anchor_blocks(lines, anchor, stop, reach=3)
hdr_at = sorted((i, l) for i, l in enumerate(lines) if HDR.search(l))
cats = [(i, l.split("  ")[0].strip()) for i, l in enumerate(lines) if is_cat(l)]
rows = []
for a, idxs in blocks:
    h = [l for i, l in hdr_at if i < a]
    if not h: continue
    h = h[-1]
    cn, cd, cc = h.index("NAME"), h.index("DESCRIPTION"), h.index("CASE PACK")
    item = ""
    for i in idxs:
        m = re.match(r"\s{0,3}(\d{4}[A-Z]?)\b", lines[i])
        if m: item = m.group(1); break
    if not item: continue
    pr = PRICE.findall(lines[a])
    name = d.col_text(lines, idxs, cn - 14, cd - 2)
    name = re.sub(r"^\d{4}[A-Z]?\s+", "", name)
    desc = d.col_text(lines, idxs, cd - 2, cc - 4)
    pack = d.col_text(lines, idxs, cc - 4, cc + 30)
    pack = re.sub(r"\$?\s?[\d,]+\.\d\d", "", pack).strip()
    cat = re.sub(r"(?i)\s*continued$", "", next((c for i, c in reversed(cats) if i < a), ""))
    shots = re.search(r"(\d+)\s*SHOTS?\b", name + " " + desc, re.I)
    rows.append(d.row(f"kellfire.com-{YEAR}-consumer-pricelist", URL, name=name.strip(), brand="", sku=item, category=cat.title(),
                      description=desc[:600], shots=shots.group(1) if shots else "",
                      price=pr[-1].replace(",", "") if len(pr) >= 2 else "", case_price=pr[0].replace(",", ""), pack=pack,
                      price_note="price = package price; case_price = price per case; FOB Wesley PA; item # is Kellner's own"))
d.write(f"kellners-{YEAR}", rows)
