"""Lynch Imports (Indiana) catalogue of July 9 2026: item #, description, case pack, CASE price. Mostly 1.3G display
(shells, crackers, salute / multishot cakes, fan slices) - those rows are written with class "1.3G" so they get
filtered; the '1.4g Consumer Products' pages are class "1.4G". Display supplies (lances, strobes, e-match, punk,
igniters, black powder, mortars) and the ATF-only '1.4 Pro' pages are skipped. Second price lines under a row
('1/1 $39') are the single-piece price. Lynch's item numbers are its import codes; they go in sku and dealer_item."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d
URL = "https://lynchimportsllc.com/wp-content/uploads/2026/07/Lynch-Imports-Catalog-July-9-2026.pdf"
STORE = "lynchimportsllc.com-2026-07-09-catalog"
lines = d.pdftext(d.download(URL, "lynch-2026.pdf")).replace("\f", "").split("\n")
PRICE_END = re.compile(r"(\d+/\d+(?:/\d+)?|each|per pound)\s+\$\s?([\d,]+(?:\.\d\d)?)\s*$")
SUBPRICE = re.compile(r"^\s*(\d+/\d+(?:/\d+)?)\s+\$\s?([\d,]+(?:\.\d\d)?)\s*$")
ITEM = r"(?:[A-Z][A-Za-z0-9\-.]*\d[A-Za-z0-9\-.]*|[A-Z]{4,}|\d{3,}[A-Z]*)(?: - [A-Z][A-Z0-9\-.]+)?"
ANCH = re.compile(r"^\s*(?:(1\.[34]G)\s+)?(?:(~?\d[\d\-]*s)\s+)?(?:(\d+(?:\.\d+)?\s?[\"”])\s+)?(?P<item>" + ITEM +
                  r")(?:\s{2,}(\d+(?:g|mm)|[A-Z]|[IVX]{1,4}|Zipper)(?=\s{2,}|\s*$))?(?:\s+(\S.*?))?\s*$")
SEG = re.compile(r"\S(?:.*?\S)?(?=\s{2,}|\s*$)")
# sections: (start pattern, class or None = skip)
SECTIONS = [(r"1\.3g Display Shells", "1.3G"), (r"^\s*60 Second Lance\s*$", None),
            (r"1\.4 Pro Products", None), (r"1\.4g Consumer Products", "1.4G")]
cls_at, cls = [], None
for i, l in enumerate(lines):
    for pat, c in SECTIONS:
        if re.search(pat, l): cls = c
    cls_at.append(cls)
start = next(i for i, c in enumerate(cls_at) if c)
is_hdr = lambda l: "Item #" in l
is_page = lambda l: bool(re.fullmatch(r"\s*\d{1,3}\s*", l))
# a section title is a lone centred line right above a header (or above the 'Hazard' line of one)
title_at = {}
for i, l in enumerate(lines):
    if is_hdr(l):
        for j in (i - 1, i - 2, i - 3):
            t = lines[j].strip()
            if t and not re.search(r"Hazard|Pkg\.|^\*|mortars above", t) and len(t) < 50 and lines[j].startswith(" " * 20):
                title_at[j] = t; break
stop = lambda l: is_hdr(l) or is_page(l) or l.strip() in title_at.values() or bool(re.search(r"Hazard\s+.*Pkg\.", l))
subs = {i for i, l in enumerate(lines) if SUBPRICE.match(l)}
anchor = lambda l: bool(PRICE_END.search(l)) and not SUBPRICE.match(l)
body = lines[:]
for i in subs: body[i] = ""
blocks = d.anchor_blocks(body, anchor, stop, reach=6)
# descriptions wrap above and below their price line; where a description visibly starts ('N shot NAME - ...',
# 'NAME - ...', '4" Union ...') between two price lines, the lines before it stay with the upper row and the
# lines from it on go to the lower row
START = re.compile(r"^\s{10,}(?:(?:JUMBO\s+)?\d+\s*shot\s+)?(?:[A-Z][A-Z0-9'’!&.\" ]{2,}\s[-–]\s|\d+(?:\.\d+)?[\"”] [A-Z]|ICON |[A-Z ]+ assortment)")
owner = {i: a for a, idxs in blocks for i in idxs}
anchors = sorted(a for a, _ in blocks)
for a, b in zip(anchors, anchors[1:]):
    st = [i for i in range(a + 1, b + 1) if START.match(body[i]) and not stop(body[i])]
    if not st or any(stop(body[i]) for i in range(a + 1, b)): continue
    s0 = st[-1] if START.match(body[b]) is None or len(st) == 1 else st[0]
    for i in range(a + 1, b):
        if i in owner or body[i].strip(): owner[i] = a if i < s0 else b
blocks = [(a, sorted(i for i, o in owner.items() if o == a and body[i].strip())) for a in anchors]
hdrs = [(i, l) for i, l in enumerate(lines) if is_hdr(l)]
rows, seen = [], set()
for a, idxs in blocks:
    if a < start or not cls_at[a]: continue
    pm = PRICE_END.search(lines[a])
    pack, price = pm.group(1), pm.group(2).replace(",", "")
    text = {i: (lines[i][:pm.start()] if i == a else lines[i]) for i in idxs}
    m = None
    for i in [a] + sorted(idxs, key=lambda j: abs(j - a)):
        m = ANCH.match(text[i])
        if m: break
    if not m: print("no item:", lines[a].strip()[:90], file=sys.stderr); continue
    hz, dur, size, item, typ, inline = m.groups()
    typ = typ or size or ""
    x_end = m.end("item")
    parts = []
    for j in idxs:
        if j == i: parts.append(inline or "")
        else: parts.extend(s.group(0) for s in SEG.finditer(text[j]) if s.start() >= x_end - 1)
    desc = " ".join(parts)
    desc = re.sub(r"\s+", " ", desc).strip()
    unit = alt = ""
    nxt = a + 1
    while nxt < len(lines) and (not lines[nxt].strip() or is_page(lines[nxt])) and nxt - a < 8: nxt += 1
    if nxt in subs:
        sp, sv = SUBPRICE.match(lines[nxt]).groups()
        if sp == "1/1": unit = sv.replace(",", "")
        else: alt = f"{sp} ${sv}"
    nm = re.match(r"(?:JUMBO\s+)?(\d+)\s*shot\s+(?:-\s+)?(.+?)\s+[-–]\s+(.*)", desc, re.I)
    if nm: shots, name, rest = nm.groups()
    else:
        parts = re.split(r"\s+[-–]\s+", desc, maxsplit=1)
        name, rest = parts[0], (parts[1] if len(parts) > 1 else "")
        s = re.search(r"(\d+)\s*shot\b", desc, re.I); shots = s.group(1) if s else ""
    title = next((t for j, t in sorted(title_at.items(), reverse=True) if j < a), "")
    if cls_at[a] == "1.4G":
        low = desc.lower()
        category = ("Roman candles" if "roman candle" in low else "Fountains" if "fountain" in low else
                    "Reloadable shells" if "canister shell" in low or "shell" in low and typ.endswith('"') else
                    f"{typ} cakes" if typ.endswith("g") else "1.4G consumer")
    else:
        category = title or "1.3g Display Shells"
    if item in seen: continue
    seen.add(item)
    rows.append(d.row(STORE, URL, name=name.strip(), sku=item, dealer_item=item, shots=shots, duration=(dur.lstrip("~")[:-1] + " s") if dur else "",
                      description=desc[:600], category=category, type=typ, pack=pack if "/" in pack else ("1/1" if pack == "each" else ""),
                      pack_text=pack, case_price=price if "/" in pack else "", unit_price=unit or ("" if "/" in pack else price),
                      price=price, alt_price=alt, **{"class": cls_at[a]},
                      price_note=("Lynch Imports catalog July 9 2026: price per case" if "/" in pack else
                                  f"Lynch Imports catalog July 9 2026: price {pack}") +
                                 ("; unit_price = single-piece price (1/1 line)" if unit else "")))
d.write("lynch-imports-2026", rows)
