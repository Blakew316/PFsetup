"""Goldfield Fireworks (Goldfield NV) public 2026 retail price list PDF:
https://goldfieldfireworks.com/images/products/2026-price-list.pdf (fetched once with the honest UA, robots checked).
Columns: Product Name | Brand | Model | Description | You Get | Price (retail, per item). Writes out/doc-goldfield-2026.jsonl"""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import json, re, subprocess, sys
WORK = _WORK
sys.path.insert(0, _DRIVE_BUILDER); sys.path.insert(0, WORK)
from pf_builder.sources import canonical_brand
from crawl import row, shots_of
URL = "https://goldfieldfireworks.com/images/products/2026-price-list.pdf"
txt = subprocess.run(["pdftotext", "-layout", WORK + "/docs_src/goldfield-2026-price-list.pdf", "-"], capture_output=True, text=True).stdout
cat, n, bad = "", 0, 0
MODEL = re.compile(r"^[A-Z0-9][A-Z0-9./-]*\d[A-Z0-9./-]*$|^\d{3,}$")
with open(WORK + "/out/doc-goldfield-2026.jsonl", "w") as fh:
    for line in txt.splitlines():
        s = line.strip()
        if not s or s in ("fi", "fl"): continue
        m = re.search(r"\$([\d,]+\.\d\d)\s*$", s)
        if not m:
            if len(s) < 90 and not re.search(r"(?i)price list|updated|open every|hours|sales tax|shipping|permit|call or text|product name|each|included|already loaded", s):
                cat = s
            continue
        f = re.split(r"\s{2,}", s[:m.start()].strip())
        if len(f) == 4:  # brand and model run together: "Epic Fireworks EP2006"
            f = [f[0]] + f[1].rsplit(" ", 1) + f[2:] if " " in f[1] and MODEL.match(f[1].rsplit(" ", 1)[1]) else f
        if len(f) == 4 and " " in f[0] and MODEL.match(f[0].rsplit(" ", 1)[-1]) is None:
            pass
        if len(f) < 5:
            # name brand model may be merged in the first field; split on a model-looking token
            toks = f[0].split()
            k = next((i for i in range(len(toks) - 1, 0, -1) if MODEL.match(toks[i])), None)
            if k is None or len(f) < 3: bad += 1; continue
            f = [" ".join(toks[:k]), toks[k]] + f[1:]
            if len(f) == 4: f = [f[0], "", f[1], f[2], f[3]]
        name, brand, model, desc, you_get = (f + [""] * 5)[:5]
        if not MODEL.match(model) and MODEL.match(brand.rsplit(" ", 1)[-1]):
            brand, model, desc, you_get = brand.rsplit(" ", 1)[0], brand.rsplit(" ", 1)[1], model, desc
        fh.write(json.dumps(row(store="doc-goldfield-2026", url=URL, name=name, brand=canonical_brand(brand) if brand.lower() not in ("no name", "no brand") else "",
                 sku=model, upcs=[], price=m.group(1).replace(",", ""), compare_at="", currency="USD", category=cat,
                 shots=shots_of(desc, name), duration="", description=(desc + "; " + you_get).strip("; ")[:600], video="", image="",
                 price_note="retail price per item (not case)"), ensure_ascii=False) + "\n"); n += 1
print("rows", n, "unparsed", bad)
