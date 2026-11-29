"""Wayne's World Fireworks 2026 consumer catalogue/price list (Wix PDF): manufacturer, maker item number,
description (name + effects run together; name is cut at the first effect word, full text kept in description),
case pack, duration, price (per case as listed)."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d
URL = "https://www.waynesworldfireworks.net/_files/ugd/181ba3_92eba53fc38a4e0f9771250549462bf0.pdf"
lines = d.pdftext(d.download(URL, "waynesworld-2026.pdf")).split("\n")
ANCH = re.compile(r"^\s{0,3}(\S.*?)\s{2,}([A-Z0-9][A-Z0-9#.\-/]{2,})\s{2,}(.*?)\s{2,}(?:(New Item)\s+)?(\d+/\d+(?:/\d+)?)\s+([:.]?\d[\d:.]*)?\s*\$\s*([\d,]+(?:\.\d\d)?)\s*$")
ANCH2 = re.compile(r"^\s{0,3}(\S.*?)\s{2,}([A-Z0-9][A-Z0-9#.\-/]{2,})()\s{2,}(?:(New Item)\s+)?(\d+/\d+(?:/\d+)?)\s+([:.]?\d[\d:.]*)?\s*\$\s*([\d,]+(?:\.\d\d)?)\s*$")
EFFECT = re.compile(r"\b(?:Red|Green|Blue|Gold|Golden|Silver|Purple|Lemon|Brocade|Crackling|Nishiki|Peon(?:y|ies)|Dahlias?|Alternating|Assorted|Titanium|White|Pink|Yellow|Orange|Premium|Whistling|Strobe|Flitter|Color(?:ed)?|Multi|Rapid|Huge|Big|Large|Loud|Willows?|Glitter|Comets?|Palms?|\d+-\d+\s*ft)\b")
stop = lambda l: bool(re.search(r"^\s*(MFR\s+ITEM|[A-Z0-9 &'/]{4,}$)|QTY|ORDER|Deposit|Restocking|^\s*April 2026", l))
match = lambda l: ANCH.match(l) or ANCH2.match(l)
blocks = d.anchor_blocks(lines, lambda l: bool(match(l)), stop, reach=2)
cats = [(i, l.strip()) for i, l in enumerate(lines) if re.fullmatch(r"\s{0,3}[A-Z0-9][A-Z0-9 &'/]{3,40}", l) and "MFR" not in l]
rows = []
for a, idxs in blocks:
    m = match(lines[a]); mfr, item, inline, new, pack, sec, price = m.groups()
    x = lines[a].find(item) + len(item)
    parts = []
    for i in idxs:
        if i == a: parts.append(inline)
        else: parts.append(re.split(r"\s{3,}", lines[i][x:].strip())[0])
    desc = re.sub(r"\s+", " ", re.sub(r"\bNew Item\b", " ", " ".join(p for p in parts if p))).strip()
    sh = re.match(r"(\d+)s\s+(.*)", desc)
    shots, rest = (sh.group(1), sh.group(2)) if sh else ("", desc)
    e = EFFECT.search(rest)
    name = rest[:e.start()].strip(" ,-") if e and e.start() > 0 else rest[:60]
    cat = re.sub(r"(?i)\s*continued$", "", next((c for i, c in reversed(cats) if i < a), ""))
    rows.append(d.row("waynesworldfireworks.net-2026-consumer-catalog", URL, name=name, brand=mfr.strip(), sku=item, shots=shots,
                      duration=sec or "", price=price.replace(",", ""), category=cat.title(), description=desc[:600], pack=pack,
                      new_item=bool(new), price_note="price as listed per case pack (wholesale catalogue, April 2026)"))
d.write("waynesworld-2026", rows)
