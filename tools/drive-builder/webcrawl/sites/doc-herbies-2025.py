"""Herbie's Famous Fireworks '2025 NEW ITEMS' catalogue PDF (12 pages; all text converted to outlines, so no text
layer). Pages are rendered with pdftoppm (300 dpi, grey), inverted (white type on dark blue) and OCR'd with
tesseract (--psm 3 word boxes, lines split at wide gaps so side-by-side items stay apart).
The item list per page (item number + name, 35 items) was read by eye from the page images and is kept in MASTER:
the condensed title face OCRs unreliably ('MS88&07', two titles merged on one line, codes dropped). Each item is
anchored on its title line in the OCR (item number, else the last name line), and OCR supplies the rest: the
description ('30 shots: wolf howl to ...'), 'Size: ...', 'Packing: 4/1', 'Ctn Size: 0.073 Cu.m'.
Two items printed with one spec block (MS8816A / MS8816B) both get it (spec_shared). 'Jumping Jack GS902 &
GS902B' gives two rows (variant_of).
Item numbers vary by line (MS####, MS-A###, FN####, FN-A###, AS###, NV###, RK####, RC###, AL###, WH####, GS###,
SP####N, ALW###B-12); sku keeps codes of that shape, sku_printed the code as printed ('FN780S' is printed with a
final S, so it gets no sku). brand = Megabanger: the products carry the Megabanger skull logo and their QR codes
lead to megabangerfireworks.com product pages (Herbie's is the distributor; the cover shows both).
QR codes (pyzbar) go to the nearest product: they are Megabanger product-page links, not YouTube, so `video`
stays empty and the link is kept in video_qr. category is inferred from the wording (category_source
'inferred'). The 200 / 500 GRAM badges are kept as weight_class. No prices in the catalogue."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re, csv, io, subprocess, tempfile, glob, difflib; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d
from PIL import Image, ImageOps
from pyzbar import pyzbar

URL = "https://herbiesfireworks.com/wp-content/uploads/2025/05/2025-NEW-ITEMS-CATALOG-v2.pdf"
STORE = "herbiesfireworks-com-2025-new-items-pdf"
BRAND = "Megabanger"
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
    parts = []
    for ws in lines.values():
        ws = sorted(ws, key=lambda w: w["x"])
        cur = [ws[0]]
        for w in ws[1:]:
            h = max(sorted(v["h"] for v in cur)[len(cur) // 2], w["h"])
            if w["x"] - (cur[-1]["x"] + cur[-1]["w"]) > 2.2 * h: parts.append(cur); cur = [w]
            else: cur.append(w)
        parts.append(cur)
    for ws in parts:
        hs = sorted(w["h"] for w in ws)
        res.append({"text": " ".join(w["t"] for w in ws).strip(), "words": ws, "x": min(w["x"] for w in ws), "y": min(w["y"] for w in ws),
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
# items per pdf page, read by eye from the page images (the condensed title face OCRs unreliably: 'MS88&07',
# 'FN7406' lost, two titles merged on one line); OCR supplies everything else
MASTER = {
    2: [(["AL599"], "Bout 2 Blow")],
    3: [(["MS8806"], "We Bleed Red / Stand Your Ground / American Way"), (["MS8807"], "Big/Bad/Finale")],
    4: [(["MS8816A"], "Freedom's Firestorm"), (["MS8816B"], "Washington's Wrath"), (["MS8815"], "High Flyer"),
        (["MS8813"], "Good Vibe")],
    5: [(["MS-A094"], "Gender Reveal"), (["MS2472"], "Sons of Liberty")],
    6: [(["MS8810"], "Fight! Fight! Fight!"), (["MS8811"], "Boujee"), (["MS8812"], "Super Cake")],
    7: [(["MS-A134"], "Whatever?!"), (["MS8809"], "Jungle Room"), (["RK4213"], "Spaced Out"), (["RC143"], "Boom Candle")],
    8: [(["FN7405"], "American Slugger"), (["FN7406"], "Chillin & Grillin"), (["FN7403"], "Under the Surface"),
        (["FN780S"], "Cone Crazy Jr.")],
    9: [(["FN7402"], "One Hot Minute"), (["FN4384"], "Heat RPG"), (["FN4386"], "Zapper Dapper Doo"),
        (["FN-A127"], "Force of Nature")],
    10: [(["AS005"], "Drone Crazy"), (["AS007"], "Dragon Flyer"), (["AS006"], "Whirlybird"),
         (["SP0981N"], "Neon Morning Glory"), (["AS008"], "Heli")],
    11: [(["NV838"], "Frog Prince"), (["NV843"], "Mr. Tractor"), (["NV1104"], "Whistling Chaser w/ Report"),
         (["GS902", "GS902B"], "Jumping Jack"), (["WH6043"], "Spring Fling"), (["ALW515B-12"], "Steel Box")],
}
rows = []
for pi, path in enumerate(sorted(glob.glob(tmp + "/p-*.png")), start=1):
    page = Image.open(path).convert("L")
    inv = ImageOps.invert(page).point(lambda v: 255 if v > 110 else 0)
    ipath = tmp + "/inv.png"; inv.save(ipath)
    lines = tsv(ipath)
    W = page.width
    # ---- titles: the items of this page (MASTER, read by eye) are anchored on the OCR line holding the item
    # number, else on the line most like the last line of the name
    prods, used, used_w = [], set(), set()
    norm = lambda t: re.sub(r"[^A-Z0-9]", "", t.upper().translate(str.maketrans("O", "0")))
    for codes, name in MASTER.get(pi, []):
        key = norm(codes[0])
        best, bs, bw = None, 0, None
        for i, l in enumerate(lines):
            if l["h"] < 55: continue                                      # titles are large type (~75 px)
            for j, w in enumerate(l["words"]):
                t = norm(w["t"])
                if len(t) < 3 or (i, j) in used_w: continue
                sc = difflib.SequenceMatcher(None, key, t).ratio()
                if sc > bs: best, bs, bw = i, sc, j
            last = re.sub(r"[^A-Z]", "", name.upper().split("/")[-1])
            sc2 = difflib.SequenceMatcher(None, last, re.sub(r"[^A-Z]", "", l["text"].upper())).ratio() * 0.9
            if sc2 > bs and i not in used: best, bs, bw = i, sc2, None
        if best is None or bs < 0.6:
            prods.append({"codes": codes, "name": name, "missing": True}); continue
        l = lines[best]
        used.add(best)
        if bw is not None:
            used_w.add((best, bw))
            # the title starts after the previous item number on the same line (two titles side by side)
            ws = l["words"]
            st = 0
            for j in range(bw - 1, -1, -1):
                if re.search(r"\d{3}", ws[j]["t"]): st = j + 1; break
            x0 = ws[st]["x"] if st < bw else ws[bw]["x"]
            # a code alone on its segment: the name is the segment just left of it on the same row
            left = [q for q in lines if q is not l and q["h"] >= 55 and abs(q["y"] - l["y"]) < 20 and 0 < l["x"] - q["x2"] < 400]
            if len(ws) == 1 and left: x0 = min(q["x"] for q in left)
            x2 = ws[bw]["x"] + ws[bw]["w"]
        else:
            x0, x2 = l["x"], l["x2"]
        top = l["y"]
        for k in range(best - 1, -1, -1):
            q = lines[k]
            if q["h"] >= 55 and 0 <= top - q["y2"] < 40 and abs(q["x"] - x0) < 120 and upper_line(q["text"]):
                used.add(k); top = q["y"]
            elif q["y2"] < top - 60: break
        prods.append({"codes": codes, "name": name, "i": best, "x": x0, "y": top, "y2": l["y2"], "x2": x2, "body": []})
    missing = [p for p in prods if p.get("missing")]
    prods = [p for p in prods if not p.get("missing")]
    # ---- body lines: below the title, same column, until the next title in that column
    for p in prods:
        nxt = min([q["y"] for q in prods if q is not p and q["y"] > p["y2"] - 5 and abs(q["x"] - p["x"]) < 400] + [1e9])
        for k, b in enumerate(lines):
            if k in used or b["y"] < p["y2"] - 5 or b["y"] >= nxt: continue
            if abs(b["x"] - p["x"]) > 120 or b["h"] >= 55: continue
            p["body"].append(b)
        others = [q["x"] for q in prods if q is not p]
        for b in list(p["body"]):                       # 'Size: ...   Packing: 1/3   Ctn Size: ...' on one row
            for k, c in enumerate(lines):
                if c in p["body"] or k in used or c["h"] >= 55: continue
                if abs(c["y"] - b["y"]) < 12 and 0 < c["x"] - b["x2"] < 800 and not any(abs(c["x"] - ox) < 150 for ox in others):
                    p["body"].append(c)
        p["body"].sort(key=lambda b: (b["y"], b["x"]))
    for p in prods:
        desc, spec = [], {}
        for b in p["body"]:
            t = b["text"]
            sm = re.match(r"(?i)size\s*[:;]\s*(.+?)\s*(?:in\b|$)", t)
            pm = re.search(r"(?i)packing\s*[:;]\s*(\d{1,3}\s*/\s*\d{1,3}(?:\s*/\s*\d{1,3})?)", t)
            cm = re.search(r"(?i)c[tf]n\s*size\s*[:;]\s*([\d.,]+)\s*cu", t)
            if sm and not re.match(r"(?i)ctn", t):           # a leading Φ (diameter) reads as @, O, D or 0
                spec["unit_size"] = re.sub(r"^(?:[@ODΦ]|0(?=\d))", "Φ", sm.group(1).strip()) + " in"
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
        if not (a.get("pack") or a.get("unit_size") or a.get("carton_size")) and b.get("pack") and abs(a["x"] - b["x"]) < 120 \
                and b["y"] - a["box"][3] < 600:
            for k in ("unit_size", "pack", "carton_size"):
                if b.get(k): a[k] = b[k]
            a["spec_shared"] = "/".join(b["codes"])
            a["shared_with"] = b
    # gram badges
    for k, l in enumerate(lines):
        if re.fullmatch(r"GRAM", l["text"].strip().upper()) and prods:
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
    for p in missing:
        p.update(desc="", box=(0, 0, 0, 0), body=[], detail="title not located by OCR (details not read)")
    for p in prods + missing:
        name = p["name"]
        sh = re.search(r"(\d+)\s*shots?\b", p["desc"], re.I)
        text = (p["name"] + " " + p["desc"]).lower()
        cat = next((c for c, pat in CATS if re.search(pat, text)), "")
        qr = p.get("qr", "") or (p["shared_with"].get("qr", "") if p.get("shared_with") else "")   # one QR for the pair
        video = qr if qr and youtube(qr) and allowed(qr) else ""
        for code in p["codes"]:
            extra = {}
            if qr and not video: extra["video_qr"] = qr
            if p.get("spec_shared"): extra["spec_shared"] = p["spec_shared"]
            if len(p["codes"]) > 1: extra["variant_of"] = "/".join(p["codes"])
            if p.get("detail"): extra["detail"] = p["detail"]
            rows.append(d.row(STORE, URL, name=name, brand=BRAND, sku=code if CODE_OK.match(code) else "",
                              sku_printed=code, category=cat, category_source="inferred" if cat else "",
                              shots=sh.group(1) if sh else "", duration="", description=p["desc"], video=video,
                              pack=p.get("pack", ""), unit_size=p.get("unit_size", ""), carton_size=p.get("carton_size", ""),
                              weight_class=p.get("gram", ""), catalog_page=pi, catalog_section="2025 New Items",
                              case_price="", unit_price="", price="", price_note="no price in the Herbie's 2025 new-items catalogue",
                              **extra))
import shutil; shutil.rmtree(tmp, ignore_errors=True)
d.write("herbies-2025", rows)
