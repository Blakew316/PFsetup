"""T-Sky Fireworks 2025 product catalogue PDF (image-only: one 100-ppi scan per page, no text layer).
Each page's embedded image is taken out with pdfimages, upscaled and OCR'd with tesseract (word boxes, --psm 4).
A product = a line holding only the item number (TS####), with the name line ('BEST BREWS  9 SHOTS') just above
and, below it, the description, 'Packing:4/1  CTN Size  Weight' and 'Unit Size  Duration: 30"'. The packing and
item number are re-read from tight crops with a character whitelist (the light grey print OCRs poorly).
Category headings ('500 GRAM CAKE', 'ROCKET', 'SMOKE' ...) come from the page/section titles; a '500' title often
OCRs as '000'/'B00' and is mapped back to 500. The small QR code beside each item is decoded with pyzbar (image
thresholded at several levels, upscaled) and gives a YouTube link; each QR goes to the nearest item above it.
The NUMERICAL INDEX page (pdf page 17: item no., name, printed page, 12-digit barcode) is the master list: it is
read cell by cell from its ruled grid and gives clean names, UPCs (check digit verified) and the sub-items of sets
(TS5571-5574 gender-reveal pieces, TS5919/5920 rack pieces, marked part_of). Detail blocks are joined by item no.
No prices in the catalogue. Descriptions are OCR text and contain recognition errors (kept as description_ocr)."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re, csv, io, subprocess, tempfile, glob; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d
from PIL import Image, ImageOps
from pyzbar import pyzbar

URL = "https://www.t-skyfireworks.com/wp-content/uploads/2026/08/2027-T-SKY-Product-Catalog.pdf"
STORE = "t-skyfireworks-com-2027-catalog-pdf"
BRAND = "T-Sky Fireworks"
OCR_SCALE = 3
CODE_LINE = re.compile(r"^\W{0,3}(T[S5$]{1,2}\s?\d{4}[A-Z]?)(?:\s+\S{1,2}){0,3}\W{0,4}$")
CATS = r"(?:RACK ASSORTMENT|CAKE|FOUNTAIN|ROCKET|SMOKE|CONFETTI|SPECIAL|SPINNER|NOVELTY|NOVELTIES|SPARKLERS?|" \
       r"FIRECRACKERS?|CANDLES?|MINE|SHELLS?|SINGLE SHOT|WHEEL|PARACHUTE|HELICOPTER|BRICK)"
HEAD = re.compile(r"^(?:([0-9BOSD]{3})\s*GRAM\s+)?(%s)$" % CATS)


def tsv(img, psm="4", extra=()):
    out = subprocess.run(["tesseract", img, "-", "--psm", psm, *extra, "tsv"], capture_output=True, text=True).stdout
    lines = {}
    for r in csv.DictReader(io.StringIO(out), delimiter="\t", quoting=csv.QUOTE_NONE):
        if r["level"] != "5" or not (r["text"] or "").strip(): continue
        k = (int(r["block_num"]), int(r["par_num"]), int(r["line_num"]))
        lines.setdefault(k, []).append({"t": r["text"], "x": int(r["left"]), "y": int(r["top"]),
                                        "w": int(r["width"]), "h": int(r["height"])})
    res = []
    for ws in lines.values():
        res.append({"text": " ".join(w["t"] for w in ws), "words": ws, "x": min(w["x"] for w in ws),
                    "y": min(w["y"] for w in ws), "x2": max(w["x"] + w["w"] for w in ws),
                    "y2": max(w["y"] + w["h"] for w in ws)})
    return sorted(res, key=lambda l: (l["y"], l["x"]))


def reocr(big, box, whitelist, pad=6):
    x0, y0, x1, y1 = box
    crop = big.crop((max(0, x0 - pad), max(0, y0 - pad), x1 + pad, y1 + pad))
    crop = crop.resize((crop.width * 2, crop.height * 2))
    outs = []
    for t in (150, 185, 215):
        with tempfile.NamedTemporaryFile(suffix=".png") as f:
            crop.point(lambda v: 255 if v > t else 0).save(f.name)
            outs.append(subprocess.run(["tesseract", f.name, "-", "--psm", "7", "-c", "tessedit_char_whitelist=" + whitelist],
                                       capture_output=True, text=True).stdout.strip())
    return outs


def qrs(native):
    found = {}
    g = ImageOps.grayscale(native)
    for t in (35, 40, 45, 50, 55, 60):
        b = g.point(lambda v: 255 if v > t * 2.55 else 0).resize((g.width * 4, g.height * 4), Image.NEAREST)
        for q in pyzbar.decode(b):
            u = q.data.decode("utf-8", "replace")
            found.setdefault(u, ((q.rect.left + q.rect.width / 2) / 4, (q.rect.top + q.rect.height / 2) / 4))
    return found


pdf = d.download(URL, "tsky-2027-catalog.pdf")
tmp = tempfile.mkdtemp(prefix="tsky-")
subprocess.run(["pdfimages", "-png", str(pdf), tmp + "/n"], check=True)
rows, cat, details, index = [], "", {}, []


def read_index(native):
    """Numerical index page: two ruled tables Item No. | Item Name | Page | Bar Code, 26 rows each (native px)."""
    im = ImageOps.grayscale(native)
    def cell(box, wl=None):
        c = im.crop((box[0] + 3, box[1] + 3, box[2] - 3, box[3] - 3)); c = c.resize((c.width * 4, c.height * 4), Image.LANCZOS)
        with tempfile.NamedTemporaryFile(suffix=".png") as f:
            c.save(f.name)
            a = ["tesseract", f.name, "-", "--psm", "7"] + (["-c", "tessedit_char_whitelist=" + wl] if wl else [])
            return subprocess.run(a, capture_output=True, text=True).stdout.strip()
    out, y0, y1, n = [], 218, 1035, 26
    for cols in ([41, 100, 277, 312, 403], [423, 482, 659, 694, 785]):
        for i in range(n):
            a, b = y0 + i * (y1 - y0) / n, y0 + (i + 1) * (y1 - y0) / n
            c = [cell((cols[k], a, cols[k + 1], b), wl) for k, wl in enumerate(["TS0123456789", None, "0123456789", "0123456789"])]
            if re.fullmatch(r"TS\d{4}", c[0]): out.append(c)
    return out


for pi, img in enumerate(sorted(glob.glob(tmp + "/n-*.png")), start=1):
    native = Image.open(img).convert("RGB")
    big = ImageOps.grayscale(native).resize((native.width * OCR_SCALE, native.height * OCR_SCALE))
    bpath = tmp + "/big.png"
    big.point(lambda v: 255 if v > 191 else 0).save(bpath)
    lines = tsv(bpath)
    S = OCR_SCALE
    items = []
    for i, l in enumerate(lines):
        txt = l["text"].strip()
        hm = HEAD.match(re.sub(r"[^A-Z0-9 ]", "", txt.upper()).strip())
        if hm and not CODE_LINE.match(txt):
            n = hm.group(1)
            n = n if n in ("200", "500") else ("500" if n else n)          # only 200 g and 500 g titles exist
            cat = f"{n} GRAM {hm.group(2)}".title() if n else hm.group(2).title()
            items.append({"head": True, "y": l["y"]}); continue
        m = CODE_LINE.match(txt)
        if not m: continue
        # item number from a whitelisted crop
        code = re.sub(r"[\s$]", "", m.group(1)).replace("TSS", "TS").replace("T5", "TS")
        for o in reocr(big, (l["x"], l["y"], l["x2"], l["y2"]), "TS0123456789"):
            mm = re.fullmatch(r"TS\d{4}[A-Z]?", o.replace(" ", ""))
            if mm: code = mm.group(0); break
        name_l = next((p for p in reversed(lines[:i]) if 0 < l["y"] - p["y"] < 3.2 * (l["y2"] - l["y"]) + 30
                       and abs(p["x"] - l["x"]) < 60 * S), None)
        items.append({"head": False, "code": code, "line": l, "idx": i, "name_l": name_l, "cat": cat,
                      "y": name_l["y"] if name_l else l["y"]})
    prods = [it for it in items if not it["head"]]
    for k, it in enumerate(prods):
        l = it["line"]
        nxt_y = min([o["y"] for o in items if o["y"] > l["y"]] + [1e9])
        body = [b for b in lines[it["idx"] + 1:] if b["y"] < nxt_y and abs(b["x"] - l["x"]) < 40 * S
                and b["y"] - l["y"] < 400 * S / 1.0]
        # stop at the 'Unit Size ... Duration' line
        desc, pack, dur, ctn, weight = [], "", "", "", ""
        for b in body:
            t = b["text"]
            if re.match(r"(?i)pac\w*", t) or re.search(r"(?i)\bC[TIOU]N\b", t):
                stop = next((w for w in b["words"][1:] if re.match(r"(?i)C[TIOU]N", w["t"])), None)
                x1 = stop["x"] - 4 if stop else b["x"] + (b["x2"] - b["x"]) // 4
                votes = [re.sub(r"\s", "", m_.group(1)) for m_ in [re.search(r"Pac\w*\W{0,2}(\d{1,3}\s?/\s?[1-9]\d{0,2})\b", t)] if m_]
                for o in reocr(big, (b["x"], b["y"], x1, b["y2"]), "Packing:0123456789/"):
                    pm = re.search(r":?(\d{1,3}/[1-9]\d{0,2})\s*$", o)
                    if pm: votes.append(pm.group(1))
                if votes: pack = max(set(votes), key=votes.count)
                wm = re.search(r"(?i)W\w*ght\W*(\d[\d.,]*)\s*kg", t)
                weight = wm.group(1).replace(",", ".") + " kg" if wm else ""
                continue
            if re.search(r"(?i)dura\w*", t) or re.match(r"(?i)(unit|un[il]t|init)\b", t):
                dm = re.search(r"(?i)D\w*ra\w*\W*(\d{1,3})", t)
                dur = dm.group(1) + " s" if dm else ""
                break
            desc.append(t)
        nm = it["name_l"]["text"] if it["name_l"] else ""
        sm = re.search(r"(\d+)\s*SHOTS?", nm, re.I)
        name = re.sub(r"\s*(\d+)\s*SHOTS?.*$", "", nm, flags=re.I).strip(" .:;'\"’“”") if nm else ""
        it.update(name=name, name_raw=nm, shots=sm.group(1) if sm else "", desc=" ".join(desc), pack=pack, dur=dur,
                  weight=weight, bottom=(body[-1]["y2"] if body else l["y2"]) / S, video="", top=it["y"] / S,
                  x=l["x"] / S)
    # QR -> nearest item above (by vertical gap from the item's text block, same column side)
    for u, (cx, cy) in qrs(native).items():
        if not re.search(r"youtu\.?be", u): continue
        cand = [it for it in prods if it["top"] < cy and not it["video"]]
        if not cand: continue
        best = min(cand, key=lambda it: abs(cy - it["bottom"]) + 0.5 * abs(cx - it["x"]))
        best["video"] = u
    for it in prods:
        details.setdefault(it["code"], dict(it, pdf_page=pi))
    if pi == 17: index = read_index(native)

# master list = the catalogue's numerical index (item no., name, printed page, barcode)
PAGE_CAT = {140: "Rack Assortment", 141: "500 Gram Cake", 142: "500 Gram Cake", 143: "500 Gram Cake", 144: "500 Gram Cake",
            145: "500 Gram Cake", 146: "500 Gram Cake", 150: "200 Gram Fountain", 151: "Special"}
PARTS = {"TS5571": "TS0505", "TS5572": "TS0505", "TS5573": "TS0506", "TS5574": "TS0506", "TS5919": "TS0805", "TS5920": "TS0805"}
for code, iname, page, bar in index:
    it = details.get(code, {})
    iname = re.sub(r"^37[5S] ", "30'S ", iname)      # '30'S' misread on the two night-time gender reveal pieces
    sm = re.match(r"(\d+)\s*'?S\s+", iname)
    name = iname[sm.end():] if sm else iname
    name = re.sub(r"[|/J\]](NIGHT)", r"(\1", name).replace("}", ")").replace("|", ")")
    name = re.sub(r"\s+\(", "(", name).strip().title().replace("'S ", "'s ").replace("Usa", "USA").replace("Ufo", "UFO")
    name = re.sub(r"(\w)'([A-Z])\b", lambda m_: m_.group(1) + "'" + m_.group(2).lower(), name)
    name = re.sub(r"(\w)'(Ll|Re|Ve|T)\b", lambda m_: m_.group(1) + "'" + m_.group(2).lower(), name)
    upc = d.normalize_gtin(bar) if bar else ""
    extra = {"part_of": PARTS[code]} if code in PARTS else {}
    if not it and code not in PARTS: extra["detail"] = "index entry only (no detail block read)"
    rows.append(d.row(STORE, URL, name=name, name_index=iname, brand=BRAND, sku=code, upcs=[upc] if upc else [],
                      category=it.get("cat") or PAGE_CAT.get(int(page or 0), ""), shots=(sm.group(1) if sm else "") or it.get("shots", ""),
                      duration=it.get("dur", ""), description_ocr=it.get("desc", ""), video=it.get("video", ""),
                      pack=it.get("pack", ""), weight=it.get("weight", ""), case_price="", unit_price="", price="",
                      price_note="no price in the T-Sky 2027 catalogue", catalog_page=page, **extra))
missing = [c for c in details if c not in {r["sku"] for r in rows}]
# The 2027 catalogue's index page doesn't read like 2025's: every product read from its own page still becomes a row.
for code in missing:
    it = details[code]
    if not re.fullmatch(r"TS\d{4}[A-Z]?", code) or not it.get("name"): continue
    rows.append(d.row(STORE, URL, name=it["name"].title(), brand=BRAND, sku=code, upcs=[], category=it.get("cat") or "",
                      shots=it.get("shots", ""), duration=it.get("dur", ""), description_ocr=it.get("desc", ""),
                      video=it.get("video", ""), pack=it.get("pack", ""), weight=it.get("weight", ""), case_price="",
                      unit_price="", price="", price_note="no price in the T-Sky 2027 catalogue",
                      catalog_page=it.get("pdf_page"), detail="product page only (not in the index)"))
d.write("tsky-2027", rows)
