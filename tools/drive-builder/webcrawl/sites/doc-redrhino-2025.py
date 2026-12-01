"""Red Rhino Fireworks (Crazy Debbies Fireworks LLC, Joplin MO) 2025 wholesale catalogue PDF (115 pp).
Two parts are read and joined by Red Rhino's 7-digit item no.:
  * product pages: item no., NAME, 'Packing: 4/24', 'Shots: 24' under a section heading (category);
  * 'Alphabetical product barcodes' pages (as in the 2026 reader): name / item no. / catalogue page / barcode,
    two columns per page. Some item numbers have several barcodes (assorted tubes, one barcode per colour);
    they are all kept in upcs and listed in barcode_variants.
Item numbers are Red Rhino's own (it is the brand/importer) -> sku. No prices in the catalogue.
Items whose number is printed only in artwork on the product page come from the barcode pages alone."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re, collections; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d
URL = "https://www.redrhinofireworks.com/wp-content/uploads/2025/01/RRFW-2025-catalog_WEB.pdf"
STORE = "redrhinofireworks.com-2025-catalog-pdf"
PDF = d.download(URL, "rrfw-2025.pdf")
FOOT = re.compile(r"www\.redrhinofireworks|866\.457")

# ---------------------------------------------------------------- barcode pages
cols = {0: [], 1: []}
for width, words in d.bbox_pages(PDF):
    flat = " ".join(w[4] for w in words)
    if "ITEM NO." not in flat or "PAGE NO" not in flat or not re.search(r"\b\d{7}\b", flat): continue
    for c in (0, 1):
        mine = [w for w in words if (w[0] < width / 2) == (c == 0)]
        for _, ln in d.lines_of(mine):
            t = " ".join(w[4] for w in ln)
            if re.search(r"www\.redrhinofireworks|ALPHABETICAL|PRODUCT NAME|ITEM NO\.|866\.457", t): continue
            cols[c].append(t)
        cols[c].append("")
bars = collections.OrderedDict()
for c in (0, 1):
    seq, name = cols[c], []
    for k, t in enumerate(seq):
        m = re.fullmatch(r"(\d{7,8})\s+(\d{1,3})", t)          # one 8-digit typo: 63011109
        if m:
            nxt = next((x for x in seq[k + 1:k + 4] if x), "")
            code = nxt if re.fullmatch(r"\d{11,14}", nxt) else ""
            nm = re.sub(r"(?:\b\d+\s+)?\bBARCODES\b\s*", "", " ".join(name)).strip()
            if nm:
                bars.setdefault(m.group(1), []).append(dict(name=nm, page=m.group(2), barcode=code,
                                                            upc=d.normalize_gtin(code) if code else ""))
            name = []
            continue
        if not t or re.fullmatch(r"\d{11,14}", t) or re.fullmatch(r"\d{1,3}", t): continue
        name.append(t)

# ---------------------------------------------------------------- product pages
ITEM = re.compile(r"(?<![\S])(\d{7})()(?=\s|$)")
prod = collections.OrderedDict()
pages = d.pdftext(PDF).split("\f")
for pno, page in enumerate(pages, 1):
    if "ALPHABETICAL PRODUCT BARCODES" in page or "Packing" not in page: continue
    lines = [l for l in page.split("\n")]
    heading = next((l.strip() for l in lines if l.strip() and not ITEM.search(l) and l.strip().isupper()
                    and not FOOT.search(l)), "")
    for m, block in d.column_blocks(page, ITEM):
        sku = m.group(1)
        name, pack, shots, extra = [], "", "", []
        for t in block:
            if FOOT.search(t): break
            pm = re.match(r"Packing:\s*(\S+)", t); sm = re.match(r"Shots:\s*(\d+)", t)
            if pm: pack = pm.group(1); continue
            if sm: shots = sm.group(1); break
            if pack: continue
            if re.fullmatch(r"New!?", t): continue
            name.append(t)
        if not pack or sku in prod: continue
        prod[sku] = dict(name=" ".join(name).strip(), pack=pack, shots=shots, category=heading.title(), page=pno)

def tcase(s):
    s = s.replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"')
    return re.sub(r"[A-Za-z]+(?:'[A-Za-z]+)?", lambda m: m.group(0) if m.group(0) in ("USA", "TX", "UFO", "II", "III", "XL", "RWB", "BBQ")
                  else m.group(0)[0].upper() + m.group(0)[1:].lower(), s)


def norm(s): return re.sub(r"[^a-z0-9]", "", s.lower())


# same product printed with different numbers on the product page and the barcode pages (e.g. Fire of Battle
# 1200762 / 1202762): join when the names match exactly and neither number is found on the other side
alias = {}
only_b = {norm(v[0]["name"]): k for k, v in bars.items() if k not in prod}
for k, v in prod.items():
    if k not in bars and norm(v["name"]) in only_b: alias[k] = only_b[norm(v["name"])]

rows = []
for sku in list(prod) + [s for s in bars if s not in prod]:
    if sku in alias.values(): continue
    p, b = prod.get(sku), bars.get(alias.get(sku, sku), [])
    upcs = []
    for x in b:
        if x["upc"] and x["upc"] not in upcs: upcs.append(x["upc"])
    names = list(dict.fromkeys(x["name"] for x in b))
    # the product-page name is set in capitals but is the reliable spelling (barcode pages have typos such as
    # "Let's Go Bo!"); the barcode name is used when the product page has none
    name = tcase(p["name"]) if p and p["name"] else (names[0] if names else "")
    kw = dict(name=name, brand="Red Rhino Fireworks", sku=sku, upcs=upcs, category=(p or {}).get("category", ""),
              shots=(p or {}).get("shots", ""), pack=(p or {}).get("pack", ""), case_price="", unit_price="",
              retail_price="", price="", price_note="no prices in the catalogue")
    if p: kw.update(name_catalog=p["name"], pdf_page=p["page"])
    if names and names[0] != name: kw["name_barcode_page"] = names[0]
    if sku in alias: kw.update(alt_skus=[alias[sku]], sku_note="product page and barcode page print different item numbers")
    if b: kw["catalog_page"] = b[0]["page"]
    if len(b) > 1 or len(names) > 1:
        kw["barcode_variants"] = [{"name": x["name"], "barcode": x["barcode"]} for x in b]
    bad = [x["barcode"] for x in b if x["barcode"] and not x["upc"]]
    if bad: kw["barcodes_invalid"] = bad
    rows.append(d.row(STORE, URL, **kw))
print(f"product pages {len(prod)}, barcode items {len(bars)}, both {len(set(prod) & set(bars))}")
d.write("redrhino-2025", rows)
