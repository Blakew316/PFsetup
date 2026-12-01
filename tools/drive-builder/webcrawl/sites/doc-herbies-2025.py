"""Herbie's Famous Fireworks '2025 NEW ITEMS' catalogue PDF (12 pages; all text converted to outlines, so no text
layer). Pages are rendered with pdftoppm (300 dpi, grey), inverted (white type on dark blue) and OCR'd with
tesseract (--psm 3 line boxes).
A product = a title line ending in the item number ('HIGH FLYER  MS8815'; long names wrap over 2-3 lines above
the code, or the code sits alone on the next line), then the description ('30 shots: wolf howl to ...'),
'Size: ...', 'Packing: 4/1', 'Ctn Size: 0.073 Cu.m'. Two items printed with one spec block (MS8816A / MS8816B)
both get it (spec_shared). 'Jumping Jack GS902 & GS902B' gives two rows.
Item numbers vary by line (MS####, MS-A###, FN####, AS###, NV###, RK####, RC###, AL###, WH####, GS###, SP####N,
ALW###B-12); only codes in that shape are kept as sku. The catalogue prints neither maker nor brand on items
(cover: Herbie's Fireworks / Megabanger), so brand = Herbie's Fireworks (the distributor's own catalogue).
category is inferred from the description wording (cake / shells / fountain ...; category_source 'inferred').
QR codes (pyzbar) go to the nearest product; YouTube links become `video`, other targets `video_qr`.
The 200 / 500 GRAM badges are kept as weight_class. No prices in the catalogue."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re, csv, io, subprocess, tempfile, glob; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d
from PIL import Image, ImageOps
from pyzbar import pyzbar

URL = "https://herbiesfireworks.com/wp-content/uploads/2025/05/2025-NEW-ITEMS-CATALOG-v2.pdf"
STORE = "herbiesfireworks-com-2025-new-items-pdf"
BRAND = "Herbie's Fireworks"
CODE = r"(?:[A-Z]{2,3}-?[A-Z]?\d{3,4}[A-Z]?(?:-\d{1,2})?)"
CODE_OK = re.compile(r"^(?:MS\d{4}[A-Z]?|MS-A\d{3}|FN\d{4}|FN-A\d{3}|AS\d{3}|NV\d{3,4}|RK\d{4}|RC\d{3}|AL\d{3}|WH\d{4}|"
                     r"GS\d{3}[A-Z]?|SP\d{4}[A-Z]?|ALW\d{3}[A-Z]?-\d{1,2})$")
SPEC = re.compile(r"(?i)^(size|packing|ctn|c[tf]n)\b")
CATS = [("Artillery Shell", r"\bshells?\b|canister"), ("Roman Candle", r"roman candle|\bballs?\b.*candle|\bcandle"),
        ("Rocket", r"\brockets?\b"), ("Fountain", r"fountain|\bspray|shower of"), ("Cake", r"\bcakes?\b|\bshots?\b"),
        ("Ground Spinner", r"spinn|\bspins\b|whirl|helicopter|fly up|flies up"), ("Smoke", r"\bsmoke\b"),
        ("Firecracker", r"firecracker|\breport\b"), ("Novelty", r"novelty|snake|popper")]


def tsv(img, psm="3"):
    out = subprocess.run(["tesseract", img, "-", "--psm", psm, "tsv"], capture_output=True, text=True).stdout
    lines = {}
    for r in csv.DictReader(io.StringIO(out), delimiter="\t", quoting=csv.QUOTE_NONE):
        if r["level"] != "5" or not (r["text"] or "").strip(): continue
        k = (int(r["block_num"]), int(r["par_num"]), int(r["line_num"]))
        lines.setdefault(k, []).append({"t": r["text"], "x": int(r["left"]), "y": int(r["top"]),
                                        "w": int(r["width"]), "h": int(r["height"])})
    res = []
    for ws in lines.values():
        hs = sorted(w["h"] for w in ws)
        res.append({"text": " ".join(w["t"] for w in ws).strip(), "x": min(w["x"] for w in ws), "y": min(w["y"] for w in ws),
                    "x2": max(w["x"] + w["w"] for w in ws), "y2": max(w["y"] + w["h"] for w in ws), "h": hs[len(hs) // 2]})
    return sorted(res, key=lambda l: (l["y"], l["x"]))


def fix_code(c):
    c = c.strip(" .,:;|").upper()
    m = re.match(r"^([A-Z]{2,3}-?[A-Z]?)([0-9OSIB]{3,4})([A-Z]?(?:-\d{1,2})?)$", c)
    if not m: return c
    return m.group(1) + m.group(2).translate(str.maketrans("OSIB", "0518")) + m.group(3)


def upper_line(t):
    letters = re.sub(r"[^A-Za-z]", "", t)
    return len(letters) >= 3 and sum(ch.isupper() for ch in letters) / len(letters) > 0.85


def youtube(u):
    return bool(re.match(r"https?://(?:www\.|m\.)?(?:youtube\.com|youtu\.be)/", u))


_robots = {}
def allowed(u):
    host = re.sub(r"^https?://([^/]+).*", r"\1", u)
    if host not in _robots:
        try: _robots[host] = d.FETCH.allowed(u)
        except Exception: _robots[host] = False
    return _robots[host]


pdf = d.download(URL, "herbies-2025-new-items.pdf")
tmp = tempfile.mkdtemp(prefix="herbies-")
subprocess.run(["pdftoppm", "-r", "300", "-gray", "-png", str(pdf), tmp + "/p"], check=True)
rows = []
for pi, path in enumerate(sorted(glob.glob(tmp + "/p-*.png")), start=1):
    page = Image.open(path).convert("L")
    inv = ImageOps.invert(page).point(lambda v: 255 if v > 110 else 0)
    ipath = tmp + "/inv.png"; inv.save(ipath)
    lines = tsv(ipath)
    W = page.width
    # ---- titles: an uppercase line ending in an item number, or a line holding only item number(s)
    prods = []
    used = set()
    for i, l in enumerate(lines):
        t = re.sub(r"[“”\"'‘’|]+\s*\w{0,3}$", "", l["text"]).strip()     # stray marks after the code
        m = re.search(r"(?:^|\s)(%s)(?:\s*&\s*(%s))?\s*$" % (CODE, CODE), t)
        if not m or not upper_line(t) or SPEC.match(t): continue
        codes = [fix_code(c) for c in m.groups() if c]
        name = t[:m.start()].strip(" -&")
        title = [l]
        # wrapped name lines above (uppercase, same column, close)
        k = i - 1
        while k >= 0 and len(title) < 4:
            p = lines[k]
            if p["y2"] > title[0]["y"] + 5 or title[0]["y"] - p["y2"] > 1.2 * max(p["h"], l["h"]) or abs(p["x"] - l["x"]) > 120 \
                    or not upper_line(p["text"]) or k in used or re.search(r"PACKAGING|NEW ITEMS", p["text"]) \
                    or re.search(r"\b%s\b" % CODE, p["text"]):
                break
            title.insert(0, p); used.add(k); name = (p["text"] + " " + name).strip(); k -= 1
        used.add(i)
        prods.append({"codes": codes, "name": name, "i": i, "x": l["x"], "y": title[0]["y"], "y2": l["y2"], "x2": l["x2"],
                      "body": []})
    # ---- body lines: below the title, same column, until the next title in that column
    for p in prods:
        nxt = min([q["y"] for q in prods if q is not p and q["y"] > p["y2"] - 5 and abs(q["x"] - p["x"]) < 400] + [1e9])
        for k, b in enumerate(lines):
            if k in used or b["y"] < p["y2"] - 5 or b["y"] >= nxt: continue
            if abs(b["x"] - p["x"]) > 120 or b["h"] > 1.6 * 45: continue
            p["body"].append(b)
    for p in prods:
        desc, spec = [], {}
        for b in p["body"]:
            t = b["text"]
            sm = re.match(r"(?i)size\s*[:;]\s*(.+?)\s*(?:in\b|$)", t)
            pm = re.search(r"(?i)packing\s*[:;]\s*(\d{1,3}\s*/\s*\d{1,3}(?:\s*/\s*\d{1,3})?)", t)
            cm = re.search(r"(?i)c[tf]n\s*size\s*[:;]\s*([\d.,]+)\s*cu", t)
            if sm and not re.match(r"(?i)ctn", t): spec["unit_size"] = sm.group(1).strip() + " in"
            if pm: spec["pack"] = re.sub(r"\s", "", pm.group(1))
            if cm: spec["carton_size"] = cm.group(1).replace(",", ".") + " cu.m"
            if sm or pm or cm or SPEC.match(t): continue
            if not re.search(r"[a-z]{3}", t): continue                    # package artwork, warnings
            desc.append(t)
        p["desc"] = re.sub(r"\s+", " ", " ".join(desc)).strip()
        p.update(spec)
        p["box"] = (p["x"], p["y"], max([b["x2"] for b in p["body"]] + [p["x2"]]), max([b["y2"] for b in p["body"]] + [p["y2"]]))
    # items printed with one shared spec block
    for a, b in zip(prods, prods[1:]):
        if not a.get("pack") and b.get("pack") and abs(a["x"] - b["x"]) < 120 and b["y"] - a["box"][3] < 600:
            for k in ("unit_size", "pack", "carton_size"):
                if b.get(k): a[k] = b[k]
            a["spec_shared"] = "/".join(b["codes"])
    # gram badges
    for k, l in enumerate(lines):
        if re.fullmatch(r"GRAM", l["text"].strip().upper()):
            num = next((n for n in lines if 0 < l["y"] - n["y2"] < 80 and abs((n["x"] + n["x2"]) - (l["x"] + l["x2"])) < 120
                        and re.fullmatch(r"[25]00", n["text"].strip())), None)
            if not num or not prods: continue
            cx, cy = (l["x"] + l["x2"]) / 2, l["y"]
            best = min(prods, key=lambda p: max(p["box"][0] - cx, 0, cx - p["box"][2]) + max(p["box"][1] - cy, 0, cy - p["box"][3]))
            best.setdefault("gram", num["text"].strip() + " g")
    # QR codes -> nearest product
    seen, pairs = {}, []
    for sc in (1, 2):
        for th in (None, 128):
            im = page if th is None else page.point(lambda v: 255 if v > th else 0)
            if sc != 1: im = im.resize((im.width // sc, im.height // sc))
            for q in pyzbar.decode(im):
                u = q.data.decode("utf-8", "replace").strip()
                seen.setdefault(u, ((q.rect.left + q.rect.width / 2) * sc, (q.rect.top + q.rect.height / 2) * sc))
    for u, (cx, cy) in seen.items():
        for n, p in enumerate(prods):
            x0, y0, x1, y1 = p["box"]
            pairs.append((max(x0 - cx, 0, cx - x1) + 1.3 * max(y0 - cy, 0, cy - y1), u, n))
    uu, nn = set(), set()
    for dist, u, n in sorted(pairs):
        if u in uu or n in nn or dist > 700: continue
        prods[n]["qr"] = u; uu.add(u); nn.add(n)
    for p in prods:
        name = re.sub(r"\s+", " ", p["name"]).strip(" -&.,")
        name = re.sub(r"(\w)['’]([A-Z])\b", lambda m_: m_.group(1) + "'" + m_.group(2).lower(), name.title())
        name = re.sub(r"\bW/\s*", "w/ ", name)
        sh = re.search(r"(\d+)\s*shots?\b", p["desc"], re.I)
        text = (p["name"] + " " + p["desc"]).lower()
        cat = next((c for c, pat in CATS if re.search(pat, text)), "")
        qr = p.get("qr", "")
        video = qr if qr and youtube(qr) and allowed(qr) else ""
        for code in p["codes"]:
            extra = {}
            if qr and not video: extra["video_qr"] = qr
            if p.get("spec_shared"): extra["spec_shared"] = p["spec_shared"]
            if len(p["codes"]) > 1: extra["variant_of"] = "/".join(p["codes"])
            rows.append(d.row(STORE, URL, name=name, brand=BRAND, sku=code if CODE_OK.match(code) else "",
                              sku_ocr=code, category=cat, category_source="inferred" if cat else "",
                              shots=sh.group(1) if sh else "", duration="", description=p["desc"], video=video,
                              pack=p.get("pack", ""), unit_size=p.get("unit_size", ""), carton_size=p.get("carton_size", ""),
                              weight_class=p.get("gram", ""), catalog_page=pi, catalog_section="2025 New Items",
                              case_price="", unit_price="", price="", price_note="no price in the Herbie's 2025 new-items catalogue",
                              **extra))
d.write("herbies-2025", rows)
