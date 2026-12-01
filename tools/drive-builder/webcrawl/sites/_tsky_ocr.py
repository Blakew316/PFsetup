"""Shared OCR reader for the T-Sky International catalogues (T-Sky 'TS' and Mecha 'MC' lines), used by
doc-tsky-2027-ts.py and doc-mecha-2026.py. The PDFs are image-only: one 150-ppi JPEG per page, no text layer.

Product pages: each page image is taken out with pdfimages, upscaled 2x, thresholded and OCR'd with tesseract
(word boxes, --psm 3). A product = a line holding only the item number (TS#### / MC####, optional letter), with
the name line ('WHITE NINJA  26 SHOTS', sometimes a second line '8 INCH 24 PIECES') just above it and, below
it, the description, 'Packing:4/1  CTN Size:0.11m3  Weight:16kgs' and 'Unit Size:...  Duration: 48"'.
The item number is re-read from a tight crop with a character whitelist and checked against the index.
Category headings (page tab '500 GRAM CAKE', in-page ribbons '200G FOUNTAIN') are read from the normal and an
inverted image (white-on-colour ribbons); an item takes the nearest heading above it in its column, else the
catalogue's contents range for its printed page. QR codes are decoded with pyzbar (several thresholds) and
each goes to the nearest item block (greedy, nearest first).

Index pages (NUMERICAL / ALPHABETICAL INDEX: ruled tables Item No. | Item Name | Page | Bar Code) are found by
their ruling; rows and columns come from the ruling lines and every cell is OCR'd on its own (psm 7, cell
upscaled 3x). Both indexes are read and vote. They are the master list: clean names, printed page and the
barcode(s) (check digit verified; 'A/B' cells give two)."""
import os, re, csv, io, subprocess, tempfile, glob, json
from multiprocessing import Pool
from PIL import Image, ImageOps
from pyzbar import pyzbar
import numpy as np
import _docfetch as d

os.environ.setdefault("OMP_THREAD_LIMIT", "1")
S = 2                                    # OCR upscale
CATWORDS = (r"CAKE|FOUNTAIN|SHELL|CANDLE|ROCKET|SPINNER|RACK|SMOKE|FIRECRACKER|SPECIALT|ASSORTMENT|SPARKLER|"
            r"HELICOPTER|NOVELT|MISSILE|AERIAL|DAYTIME|SNAP|LANTERN|CONFETTI|ROBOT|BARRAGE|GIRANDOLA|CANISTER|"
            r"MINE|WHEEL|PARACHUTE|ARTILLERY|PROMOTIONAL|FINALE")


def tsv(path, psm="3"):
    out = subprocess.run(["tesseract", path, "-", "--psm", psm, "tsv"], capture_output=True, text=True).stdout
    lines = {}
    for r in csv.DictReader(io.StringIO(out), delimiter="\t", quoting=csv.QUOTE_NONE):
        if r["level"] != "5" or not (r["text"] or "").strip(): continue
        k = (int(r["block_num"]), int(r["par_num"]), int(r["line_num"]))
        lines.setdefault(k, []).append({"t": r["text"], "x": int(r["left"]), "y": int(r["top"]),
                                        "w": int(r["width"]), "h": int(r["height"])})
    res = []
    for ws in lines.values():
        hs = sorted(w["h"] for w in ws)
        res.append({"text": " ".join(w["t"] for w in ws).strip(), "words": ws, "x": min(w["x"] for w in ws),
                    "y": min(w["y"] for w in ws), "x2": max(w["x"] + w["w"] for w in ws),
                    "y2": max(w["y"] + w["h"] for w in ws), "h": hs[len(hs) // 2]})
    return sorted(res, key=lambda l: (l["y"], l["x"]))


def ocr_line(img, psm="7", wl=None):
    with tempfile.NamedTemporaryFile(suffix=".png") as f:
        img.save(f.name)
        a = ["tesseract", f.name, "-", "--psm", psm] + (["-c", "tessedit_char_whitelist=" + wl] if wl else [])
        return subprocess.run(a, capture_output=True, text=True).stdout.strip()


# ---------------------------------------------------------------- index pages
def ruling(gray):
    a = np.array(gray) < 140
    def runs(v, thr):
        idx = [i for i, x in enumerate(v) if x > thr]
        out = []
        for i in idx:
            if out and i - out[-1][-1] <= 2: out[-1].append(i)
            else: out.append([i])
        return [sum(g) / len(g) for g in out]
    return runs(a.mean(1), 0.35), runs(a.mean(0), 0.35), a


def read_index(gray):
    """-> list of dicts {code, name, page, bar} from a ruled index page, or None if the page is not one."""
    hl, vl, a = ruling(gray)
    if len(hl) < 15 or len(vl) < 6: return None
    # vertical lines: keep those that span the table height; group into tables of 5 lines (4 columns)
    top, bot = hl[0], hl[-1]
    vs = [x for x in vl if a[int(top) + 5:int(bot) - 5, int(x)].mean() > 0.8]
    if len(vs) == 10: tables = [vs[:5], vs[5:]]
    elif len(vs) == 5: tables = [vs]
    elif len(vs) > 5:
        gaps = [vs[i + 1] - vs[i] for i in range(len(vs) - 1)]
        k = gaps.index(min(gaps[3:-3] or gaps))
        tables = [vs[:k + 1], vs[k + 1:]]
    else: return None
    out = []
    for cols in tables:
        if len(cols) < 5: continue
        cols = cols[:5]
        # header row: decide column roles from header text
        hdr = [ocr_line(cell(gray, (cols[k], hl[0], cols[k + 1], hl[1]))) for k in range(4)]
        roles = []
        for h in hdr:
            h = h.lower()
            roles.append("code" if "no" in h and "item" in h else "name" if "name" in h else
                         "page" if "pag" in h else "bar" if "bar" in h or "code" in h else "?")
        if "code" not in roles or "name" not in roles:
            roles = ["code", "name", "page", "bar"] if (cols[1] - cols[0]) < (cols[2] - cols[1]) else ["name", "code", "page", "bar"]
        for i in range(1, len(hl) - 1):
            y0, y1 = hl[i], hl[i + 1]
            if y1 - y0 < 15: continue
            rec = {}
            for k, role in enumerate(roles):
                wl = {"code": "TSMCO0123456789ABCDEFGHIJKLNPRUVWXYZ", "page": "0123456789",
                      "bar": "0123456789/"}.get(role)
                rec[role] = ocr_line(cell(gray, (cols[k], y0, cols[k + 1], y1)), wl=wl)
            if rec.get("code") or rec.get("name"): out.append(rec)
    return out


def cell(gray, box):
    x0, y0, x1, y1 = box
    c = gray.crop((int(x0) + 4, int(y0) + 4, int(x1) - 3, int(y1) - 3))
    c = c.resize((c.width * 3, c.height * 3), Image.LANCZOS)
    return ImageOps.expand(c, 20, fill=255)


# ---------------------------------------------------------------- product pages
def qrs(native):
    found = {}
    g = ImageOps.grayscale(native)
    for sc in (1, 2):
        for t in (None, 90, 128, 160):
            b = g if t is None else g.point(lambda v: 255 if v > t else 0)
            if sc != 1: b = b.resize((b.width * sc, b.height * sc), Image.NEAREST)
            for q in pyzbar.decode(b):
                u = q.data.decode("utf-8", "replace").strip()
                found.setdefault(u, ((q.rect.left + q.rect.width / 2) / sc, (q.rect.top + q.rect.height / 2) / sc))
    return found


def headings(gray):
    """Category headings: the page tab (white on a ribbon at the top centre, read from an inverted crop) and
    in-page headings (uppercase short lines of the category vocabulary, grey on white)."""
    out = []
    W = gray.width
    c = gray.crop((int(0.33 * W), 12, int(0.67 * W), 82))
    c = c.resize((c.width * 2, c.height * 2), Image.LANCZOS)
    for im in (c.point(lambda v: 0 if v > 200 else 255), c.point(lambda v: 255 if v > 170 else 0)):
        t = re.sub(r"[^A-Z0-9 ()\-]", " ", ocr_line(ImageOps.expand(im, 20, fill=255)).upper())
        t = re.sub(r"GRAM\s*[GC]AKE", "GRAM CAKE", t)
        if re.search(CATWORDS, t) and clean_heading(t):
            out.append({"t": t, "x": 0, "x2": W, "y": 0, "y2": 1, "W": W}); break
    im = gray.point(lambda v: 255 if v > 175 else 0)
    with tempfile.NamedTemporaryFile(suffix=".png") as f:
        im.save(f.name)
        for l in tsv(f.name, "11"):
            if l["y"] < 90: continue
            t = re.sub(r"[^A-Z0-9 ()\-]", "", l["text"].upper()).strip(" -")
            if not re.search(CATWORDS, t) or "SHOT" in t or len(t.split()) > 6: continue
            if re.search(r"[a-z]{3}", l["text"]): continue
            if l["h"] < 16 or max(len(w) for w in t.split()) > 13: continue
            out.append({"t": t, "x": l["x"], "x2": l["x2"], "y": l["y"], "y2": l["y2"], "W": W})
    return out


def clean_heading(t):
    if re.search(r"\bNEW\b", t): t = re.sub(r"^.*?\bNEW\b[\s.-]*", "", t)
    m = re.search(r"(?:\b([0-9OSBDZ])[0-9OG]{2,3}\s?(?:G|GRAM)?\b[\s.-]*)?([A-Z][A-Z ()\-]*)$", t.strip())
    if not m or not re.search(CATWORDS, m.group(2)): return ""
    g = ""
    if m.group(1):
        g = ("200" if m.group(1) in "2Z" else "500") + " GRAM "
    t = g + re.sub(r"^GRAM\s+", "", m.group(2).strip())
    t = re.sub(r"(\s+[A-Z]{1,2})+$", "", re.sub(r"\s+", " ", t)).strip(" -")
    return t.title().replace("(", " (").replace("  ", " ").replace("( ", "(")


def parse_page(args):
    pi, path, code_re = args
    native = Image.open(path).convert("RGB")
    gray = ImageOps.grayscale(native)
    idx = read_index(gray)
    if idx is not None:
        return {"pi": pi, "index": idx}
    big = gray.resize((gray.width * S, gray.height * S), Image.LANCZOS)
    with tempfile.NamedTemporaryFile(suffix=".png") as f:
        big.point(lambda v: 255 if v > 200 else 0).save(f.name)
        lines = tsv(f.name, "3")
    CODE = re.compile(r"^\W{0,3}(%s)\s?([0-9OoIlSB$]{4})([A-Z]?)(?:\s+\S{1,3}){0,4}\W{0,4}$" % code_re)
    items = []
    for i, l in enumerate(lines):
        m = CODE.match(l["text"])
        if not m: continue
        raw = l["text"]
        votes = []
        x0, y0, x1, y1 = l["x"], l["y"], l["x2"], l["y2"]
        crop = big.crop((max(0, x0 - (50 if len(m.group(1)) == 1 else 8)), max(0, y0 - 8), x1 + 14, y1 + 8))
        for t in (150, 190, 215):
            o = ocr_line(ImageOps.expand(crop.point(lambda v: 255 if v > t else 0), 20, fill=255), wl="TSMC0123456789ABCDEF")
            votes.append(o.replace(" ", ""))
        votes.append(norm_code(m.group(1), m.group(2), m.group(3)))
        items.append({"line": l, "i": i, "votes": votes, "raw": raw})
    code_idx = {it["i"] for it in items}
    prods = []
    for it in items:
        l = it["line"]
        h = max(l["h"], 10)
        # name line(s) just above
        names, ref = [], l
        for p in reversed(lines[:it["i"]]):
            if p["y2"] > ref["y"] + h * 0.5: continue
            if ref["y"] - p["y2"] > 1.6 * h: break
            if abs(p["x"] - l["x"]) > 40 * S: continue
            if re.search(r"[a-z]{3}", p["text"]) and not re.search(r"SHOTS?", p["text"]): break
            names.insert(0, p); ref = p
            if len(names) == 2: break
        if len(names) == 2 and not re.search(r"(?i)\b(INCH|PIECES|PCS|SHOTS?|WITH|\()", names[1]["text"]) \
                and not re.search(r"(?i)\b(INCH|PIECES|PCS|SHOTS?)", names[0]["text"]):
            # two plain lines: keep both only if they look like one wrapped title
            pass
        body, last = [], l
        for b in lines[it["i"] + 1:]:
            if b["y"] < l["y2"] - 2: continue
            if abs(b["x"] - l["x"]) > 30 * S: continue
            if b["y"] - last["y2"] > 2.6 * h: break
            if lines.index(b) in code_idx: break
            body.append(b); last = b
            if re.search(r"(?i)dura\w*\W*\d", b["text"]): break
        desc, pack, dur, ctn, weight, usize = [], "", "", "", "", ""
        for b in body:
            t = b["text"]
            pm = re.search(r"(?i)Pac\w*\s*[:;.]?\s*(\d{1,3}\s*/\s*\d{1,3}(?:\s*/\s*\d{1,3})?)", t)
            cm = re.search(r"(?i)C[TIl]N\s*Size\W*([\d.,]+)\s*m", t)
            wm = re.search(r"(?i)We\w*ght\W*([\d.,]+)\s*kg", t)
            um = re.search(r"(?i)Unit\s*Size\W*(.+?)(?:\s+Dura|$)", t)
            dm = re.search(r"(?i)Dura\w*\W*(\d{1,3}(?:\"?/\d{1,3})*)", t)
            if pm: pack = re.sub(r"\s", "", pm.group(1))
            if cm: ctn = cm.group(1).replace(",", ".") + " m3"
            if wm: weight = wm.group(1).replace(",", ".") + " kg"
            if um: usize = um.group(1).strip()
            if dm: dur = dm.group(1).replace('"', "") + " s"
            if not (pm or cm or wm or um or dm): desc.append(t)
        nm = " ".join(p["text"] for p in names)
        sm = re.search(r"(\d+)\s*SHOTS?\b", nm, re.I)
        top = names[0]["y"] if names else l["y"]
        prods.append({"votes": it["votes"], "name_ocr": nm, "shots": sm.group(1) if sm else "",
                      "desc": re.sub(r"\s+", " ", " ".join(desc)).strip(), "pack": pack, "dur": dur, "ctn": ctn,
                      "weight": weight, "unit_size": usize,
                      "box": (l["x"] / S, top / S, max([b["x2"] for b in body] + [l["x2"]]) / S,
                              (body[-1]["y2"] if body else l["y2"]) / S)})
    heads = headings(gray)
    W = gray.width
    for p in prods:
        x0, y0, x1, _ = p["box"]
        cand = [hd for hd in heads if hd["y2"] < y0 + 5 and
                (hd["x2"] - hd["x"] > 0.55 * W or (hd["x2"] > x0 - 0.12 * W and hd["x"] < x0 + 0.45 * W))]
        p["heading"] = clean_heading(max(cand, key=lambda hd: hd["y"])["t"]) if cand else ""
    # QR -> nearest block (greedy)
    q = qrs(native)
    pairs = []
    for u, (cx, cy) in q.items():
        for k, p in enumerate(prods):
            x0, y0, x1, y1 = p["box"]
            dist = max(x0 - cx, 0, cx - x1) + 1.3 * max(y0 - cy, 0, cy - y1)
            pairs.append((dist, u, k))
    used_u, used_k = set(), set()
    for dist, u, k in sorted(pairs):
        if u in used_u or k in used_k or dist > 260: continue
        prods[k]["qr"] = u; used_u.add(u); used_k.add(k)
    for dist, u, k in sorted(pairs):                   # more QR codes than items (set pieces): keep them as extras
        if u in used_u or dist > 500: continue
        prods[k].setdefault("qr_more", []).append(u); used_u.add(u)
    return {"pi": pi, "prods": prods, "unassigned_qr": [u for u in q if u not in used_u]}


def norm_code(pre, digits, suf=""):
    pre = pre.replace("$", "S").replace("5", "S").replace("0", "C").replace("O", "C").replace("G", "C")
    pre = "TS" if pre.startswith("T") else "MC"
    digits = digits.translate(str.maketrans("OoIlSB$", "0011585"))
    return pre + digits + (suf or "")


def fix_index_code(c):
    c = c.replace(" ", "").upper()
    m = re.match(r"^(TS|T5|TSS|MC|MG|M[CO])([0-9OISB]{4})([A-Z]?)$", c)
    if not m: return ""
    return norm_code(m.group(1), m.group(2), m.group(3))


def run(pdf, code_re, workers=3, cache=None):
    """OCR every page (in parallel). Returns (pages, index_records)."""
    if cache and os.path.exists(cache):
        data = json.load(open(cache))
        return data["pages"], data["index"]
    tmp = tempfile.mkdtemp(prefix="tskyocr-")
    subprocess.run(["pdfimages", "-png", str(pdf), tmp + "/n"], check=True)
    imgs = sorted(glob.glob(tmp + "/n-*.png"))
    jobs = [(pi, p, code_re) for pi, p in enumerate(imgs, start=1)]
    with Pool(workers) as pool:
        res = []
        for r in pool.imap_unordered(parse_page, jobs):
            res.append(r)
            print(f"page {r['pi']}: {'index ' + str(len(r['index'])) if 'index' in r else str(len(r['prods'])) + ' items'}", flush=True)
    res.sort(key=lambda r: r["pi"])
    import shutil; shutil.rmtree(tmp, ignore_errors=True)
    pages = [r for r in res if "prods" in r]
    index = [dict(rec, pdf_page=r["pi"]) for r in res if "index" in r for rec in r["index"]]
    if cache: json.dump({"pages": pages, "index": index}, open(cache, "w"))
    return pages, index


def merge_index(index):
    """code -> {names:[...], pages:[...], upcs:[...]} from all index readings (numerical + alphabetical)."""
    out = {}
    for rec in index:
        code = fix_index_code(rec.get("code", ""))
        if not code: continue
        e = out.setdefault(code, {"names": [], "pages": [], "upcs": [], "bars": []})
        nm = re.sub(r"\s+", " ", (rec.get("name") or "").replace("|", "")).strip(" .,:;'‘’\"_-")
        if nm: e["names"].append(nm)
        pg = re.sub(r"\D", "", rec.get("page") or "")
        if pg: e["pages"].append(int(pg))
        bar = rec.get("bar") or ""
        e["bars"].append(bar)
        for b in re.split(r"[/|]", bar):
            g = d.normalize_gtin(b)
            if g and g not in e["upcs"]: e["upcs"].append(g)
    for e in out.values():
        e["page"] = max(set(e["pages"]), key=e["pages"].count) if e["pages"] else None
        e["name"] = max(set(e["names"]), key=lambda n: (e["names"].count(n), -bool(re.match(r"\d+'S ", n)))) if e["names"] else ""
        clean = [n for n in e["names"] if not re.match(r"\d+'?S\s", n)]
        if clean: e["name"] = max(set(clean), key=clean.count)
    return out


def pick_code(votes, known, name_ocr=""):
    """Item number from the readings: codes found in the index win; among those, the one whose index name is
    most like the name read above the code (a misread digit can give another real item number)."""
    import difflib
    good = [norm_code(m.group(1), m.group(2), m.group(3)) for v in votes
            for m in [re.match(r"^(TS|MC|T5|M[CG0O]|C)([0-9OISB]{4})([A-Z]?)$", v)] if m]
    inidx = [c for c in good if c in known]
    if inidx:
        nm = re.sub(r"\s*\d+\s*SHOTS?.*$", "", name_ocr, flags=re.I).upper()
        def score(c):
            sim = max([difflib.SequenceMatcher(None, nm, re.sub(r"^\d+'?S\s+", "", n.upper())).ratio()
                       for n in known[c]["names"]] or [0]) if nm else 0
            return sim + 0.1 * inidx.count(c)
        return max(set(inidx), key=score)
    return max(set(good), key=good.count) if good else ""


def titlecase(s):
    s = re.sub(r"(\d)1NCH\b", r"\1 INCH", s)
    s = re.sub(r"(\d)\s*INCH\b", r"\1 INCH", s)
    s = re.sub(r"\s+\)", ")", s).title()
    s = re.sub(r"(\w)['’]([A-Z])\b", lambda m: m.group(1) + "'" + m.group(2).lower(), s)
    s = re.sub(r"(\w)'(Ll|Re|Ve|T)\b", lambda m: m.group(1) + "'" + m.group(2).lower(), s)
    s = re.sub(r"\b(Usa|Ufo|Rwb|Ii|Iii|Ak|Diy|Tnt|Ti|Usaf|Mc)\b", lambda m: m.group(1).upper(), s)
    s = re.sub(r"(\d)(St|Nd|Rd|Th|S)\b", lambda m: m.group(1) + m.group(2).lower(), s)
    return s


CANON = [("Handhold Fountain", r"HANDHOLD"), ("Cake Assortment", r"CA[KR]E\W*ASSORT"), ("Girandolas", r"GIRANDOL"),
         ("Compound Finale", r"COMPOUND|FINALE"), ("Cake", r"CA[KR]E"), ("Fountain", r"FOUNT|OUNTAIN"),
         ("Roman Candle Barrage", r"BARRAGE"), ("Roman Candle", r"CANDLE"), ("Rack Assortment", r"RACK\W*\(?ASSORT"),
         ("Artillery Shell", r"ARTILLER|CANIST|PRELOAD"), ("Rack", r"\bRACK"), ("Rocket", r"ROCKET"),
         ("Missile", r"MISSILE"), ("Spinner", r"SPINNER"), ("Helicopter", r"HELICOP"), ("Sparkler", r"SPARKLER"),
         ("Firecracker", r"CRACKER|CRACK\b"), ("Daytime", r"DAYTIME|PARACHUTE|CONFETTI"), ("Smoke", r"SMOKE"),
         ("Specialty", r"SPECIAL"), ("Assortment", r"ASSORT"), ("Dancing Robot", r"ROBOT"), ("Adult Snap", r"SNAP"),
         ("Wheel", r"WHEEL"), ("Sky Lantern", r"LANTERN")]
GRAMMED = {"Cake Assortment", "Girandolas", "Compound Finale", "Cake", "Fountain"}


def canon(heading):
    """Garbled OCR heading -> canonical category ('500 Gram Cake', 'Roman Candle', ...); '' if none fits."""
    t = heading.upper()
    for name, pat in CANON:
        if re.search(pat, t):
            g = re.match(r"([25]00) GRAM", t)
            return (g.group(1) + " Gram " + name) if g and name in GRAMMED else name
    return ""


def upc_matches(upc, code, others=()):
    """T-Sky / Mecha barcodes carry the item number: 841527 1 5474 2 = TS5474 (digits 8-11). Colour/size variants
    (A/B, F...) take a neighbouring number (TS5100F = ...15106.): accepted when within 9 and no other indexed item
    has that number."""
    n, c = upc[7:11], re.sub(r"\D", "", code)[:4]
    if n == c: return True
    return n not in others and abs(int(n) - int(c)) <= 9


def contents_cat(page, ranges):
    if page is None: return ""
    hits = [c for (a, b, c) in ranges if a <= page <= b]
    return hits[0] if len(set(hits)) == 1 else ""


def youtube(u):
    return bool(re.match(r"https?://(?:www\.|m\.)?(?:youtube\.com|youtu\.be)/", u))


_robots = {}
def video_allowed(u):
    host = re.sub(r"^https?://([^/]+).*", r"\1", u)
    if host not in _robots:
        try: _robots[host] = d.FETCH.allowed(u)
        except Exception: _robots[host] = False
    return _robots[host]


def build_rows(pages, index, store, url, brand_of, ranges, section_of, price_note):
    idx = merge_index(index)
    known = set(idx)
    details = {}
    for pg in pages:
        for p in pg["prods"]:
            code = pick_code(p["votes"], idx, p.get("name_ocr", ""))
            if not code: continue
            p = dict(p, pdf_page=pg["pi"])
            prev = details.get(code)
            if prev is None:
                details[code] = p
            else:                                  # same item shown twice: fill gaps
                for k, v in p.items():
                    if v and not prev.get(k): prev[k] = v
    # set members named inside a rack description: 'MC2809/GRAFT REX/10 SHOTS:'
    part_of = {}
    for code, p in details.items():
        for m in re.finditer(r"\b((?:TS|MC)\d{4}[A-Z]?)\s*/", p.get("desc", "")):
            if m.group(1) != code: part_of.setdefault(m.group(1), code)
    rows = []
    numbers = {re.sub(r"\D", "", c)[:4] for c in idx}
    codes = list(idx) + [c for c in details if c not in idx]
    for code in codes:
        e = idx.get(code, {})
        p = details.get(code, {})
        iname = e.get("name", "")
        sm = re.match(r"(\d+)\s*'?\s*S\s+", iname)
        name = iname[sm.end():] if sm else iname
        if not name:
            nm = re.sub(r"\s*\d+\s*SHOTS?.*$", "", p.get("name_ocr", ""), flags=re.I).strip(" .:;'\"’“”-")
            name = nm
        if not name: continue
        page = e.get("page")
        cat = contents_cat(page, ranges) or canon(p.get("heading", ""))
        qr = p.get("qr", "")
        if not re.match(r"https?://[^/]+/.+", qr): qr = ""        # site home pages and non-links are not product QRs
        video, video_qr = "", ""
        if qr:
            if youtube(qr) and video_allowed(qr): video = qr
            else: video_qr = qr
        extra = {}
        if code in part_of: extra["part_of"] = part_of[code]
        if not p: extra["detail"] = "index entry only (no detail block read)"
        if not e and not re.search(r"[A-Z]{3,}\s+[A-Z]{3,}|^[A-Z]{4,}", p.get("name_ocr", "")): continue
        if not e and re.search(r"\b(?=\w*\d)(?=\w*[A-Z])\w{3,}\b", re.sub(r"\d+\s*SHOTS?.*$", "", p.get("name_ocr", ""))): continue
        upcs = [u for u in e.get("upcs", []) if upc_matches(u, code, numbers - {re.sub(r"\D", "", code)[:4]})]
        if len(upcs) < len(e.get("upcs", [])):
            extra["upcs_other_item"] = [u for u in e.get("upcs", []) if u not in upcs]
        if not e: extra["detail"] = "product page only (not in the index)"
        if video_qr: extra["video_qr"] = video_qr
        more = [u for u in p.get("qr_more", []) if youtube(u) and video_allowed(u)]
        if more: extra["videos_more"] = more
        rows.append(d.row(store, url, name=titlecase(name), name_index=iname, name_ocr=p.get("name_ocr", ""),
                          brand=brand_of(code), sku=code, upcs=upcs, category=cat,
                          shots=(sm.group(1) if sm else "") or p.get("shots", ""), duration=p.get("dur", ""),
                          description=p.get("desc", ""), video=video, pack=p.get("pack", ""),
                          carton_size=p.get("ctn", ""), weight=p.get("weight", ""), unit_size=p.get("unit_size", ""),
                          category_heading=p.get("heading", ""), catalog_section=section_of(code, page), catalog_page=page, pdf_page=p.get("pdf_page"),
                          case_price="", unit_price="", price="", price_note=price_note, **extra))
    return rows
