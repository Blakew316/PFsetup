"""Raccoon Fireworks 2026 full product catalogue PDF (85 pdf pages = two-page spreads, image-only: one 96-ppi
2560x960 JPEG per spread, no text layer). Each spread is upscaled 2x and OCR'd with tesseract (--psm 3); the
word boxes are regrouped into text segments by their own gaps (tesseract's lines run across columns here).
Three kinds of pages:
- consumer item cards (Raccoon RA..., Monkey Mania MM... section): item number line ('RA53676', '9 SHOTS' beside
  it, '350G' badge above), the name in large type below, then 'Unit Size:', 'Duration (sec):', 'Packing:',
  'Case Size (cbm):' and a short description paragraph (beside or below; each paragraph goes to the nearest card).
  The item number is re-read from a whitelisted crop and checked against the index (with the name as tie-break).
  Category = the vertical tab on the page edge ('RDX CAKE', 'SMOKE ITEMS').
- the item index at the end (ITEM NO. | NAME | PAGE, sorted both by number and by name): the master list for the
  consumer items (names, printed page).
- Pro Line / 1.3G tables (No. | Item # | Name | Caliber | Shots | Performance | Duration | Packing | ...): one row
  per item number, cells taken by the header columns; category = the page title ('RACCOON PRO LINE CAKE').
QR codes (pyzbar) go to the nearest card; YouTube links become `video`, other targets `video_qr`.
brand: MM... items Monkey Mania Fireworks, everything else Raccoon Fireworks. sku kept only in the maker's patterns
(RA + 4-6 digits + optional letters / variant list; MM, MM- or MML/MMW/MMT + number). No UPCs or prices in the
catalogue. OCR word boxes are cached in <webcrawl>/cache/ocr-raccoon-2026.json (delete to re-OCR)."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re, csv, io, subprocess, tempfile, glob, json, difflib; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d
from multiprocessing import Pool
from PIL import Image, ImageOps
from pyzbar import pyzbar

_os.environ.setdefault("OMP_THREAD_LIMIT", "1")
URL = "https://raccoonfireworksusa.com/wp-content/uploads/2026/08/2026-raccoon-product-catalog.pdf"
STORE = "raccoonfireworksusa-com-2026-catalog-pdf"
S = 2
CACHE = d.WORK / "cache" / "ocr-raccoon-2026.json"
RA_OK = re.compile(r"^RA\d{4,6}(?:[A-Z]{1,2}(?:/[A-Z])*)?$")
MM_OK = re.compile(r"^MM(?:-?(?:[A-Z]{1,3})?\d{3,6}|L\d{3}|[A-Z]{1,2}\d{3,5})(?:[A-Z]{0,2}|C\d{1,3}C?)(?:/[A-Z])*$")
SPEC = re.compile(r"(?i)^(unit\s*size|duration|packing|case\s*size|c[a-z]{2}e\s*size)")


def ok_code(c):
    return bool(RA_OK.match(c) or MM_OK.match(c))


def fix_code(c):
    c = c.strip(" .,:;|_").upper().replace("—", "-").replace("–", "-")
    m = re.match(r"^R[AQ4]([0-9SOIBZGTDN]{4,7})((?:[A-D]|[A-D]/[A-D8](?:/[A-D8])*)?)$", c)
    if m:
        raw, suf = m.group(1), m.group(2)
        if not suf and len(raw) >= 5 and raw[-1] in "ABCD": raw, suf = raw[:-1], raw[-1]
        digits = raw.translate(str.maketrans("SOIBZGTDN", "501826701"))
        if 4 <= len(digits) <= 6:
            return "RA" + digits + suf.replace("8", "B")
    c = re.sub(r"/8\b", "/B", c)
    m = re.match(r"^MM(-?)([A-Z]{0,3})([0-9SOIB]{3,6})((?:[A-Z]{0,2}|C\d{1,3}C?)(?:/[A-Z])*)$", c)
    if m:
        pre, dg, suf = m.group(2), m.group(3), m.group(4)
        if not suf and dg[-1] == "B" and len(dg) > 3: dg, suf = dg[:-1], "B"
        if pre and pre[-1] in "IO": dg = pre[-1] + dg; pre = pre[:-1]
        return "MM" + m.group(1) + pre + dg.translate(str.maketrans("SOIB", "5018")) + suf
    return c


def words(path, psm="3", wl=None):
    out = subprocess.run(["tesseract", path, "-", "--psm", psm] + (["-c", "tessedit_char_whitelist=" + wl] if wl else []) + ["tsv"], capture_output=True, text=True).stdout
    ws = []
    for r in csv.DictReader(io.StringIO(out), delimiter="\t", quoting=csv.QUOTE_NONE):
        if r["level"] != "5" or not (r["text"] or "").strip(): continue
        ws.append({"t": r["text"], "x": int(r["left"]), "y": int(r["top"]), "w": int(r["width"]), "h": int(r["height"])})
    return ws


def segments(ws, gap=1.6):
    segs = []
    for w in sorted(ws, key=lambda w: w["x"]):
        cy = w["y"] + w["h"] / 2
        best = None
        for s in segs:
            l = s[-1]
            hh = max(l["h"], w["h"])
            if abs(l["h"] - w["h"]) > 0.6 * hh: continue
            if abs((l["y"] + l["h"] / 2) - cy) < 0.45 * hh and -5 <= w["x"] - (l["x"] + l["w"]) <= gap * hh:
                best = s; break
        if best is not None: best.append(w)
        else: segs.append([w])
    out = []
    for s in segs:
        hs = sorted(v["h"] for v in s)
        out.append({"text": " ".join(v["t"] for v in s), "words": s, "x": s[0]["x"], "y": min(v["y"] for v in s),
                    "x2": max(v["x"] + v["w"] for v in s), "y2": max(v["y"] + v["h"] for v in s), "h": hs[len(hs) // 2]})
    return sorted(out, key=lambda l: (l["y"], l["x"]))


def ocr_crop(img, box, wl):
    x0, y0, x1, y1 = box
    c = img.crop((max(0, x0 - 8), max(0, y0 - 8), x1 + 10, y1 + 8))
    res = []
    for t in (None, 150):
        im = c if t is None else c.point(lambda v: 255 if v > t else 0)
        im = ImageOps.expand(im, 20, fill=255)
        with tempfile.NamedTemporaryFile(suffix=".png") as f:
            im.save(f.name)
            res.append(subprocess.run(["tesseract", f.name, "-", "--psm", "7", "-c", "tessedit_char_whitelist=" + wl],
                                      capture_output=True, text=True).stdout.strip())
    return res


CODE_TOKEN = re.compile(r"^(?:R[AQ][0-9SOIBZ]{4,6}[A-Z]{0,2}(?:/[A-Z])*|MM-?[A-Z0-9]{3,9}(?:/[A-Z])*)$")


def more_qr(path, have):
    """Second QR pass (the 96-ppi codes are small): upscaled 3x, several thresholds."""
    g = ImageOps.grayscale(Image.open(path))
    seen = {q["u"] for q in have}
    out = []
    for sc in (3, 4):
        big = g.resize((g.width * sc, g.height * sc), Image.LANCZOS)
        for t in (None, 90, 120, 150, 180):
            b = big if t is None else big.point(lambda v: 255 if v > t else 0)
            for q in pyzbar.decode(b):
                u = q.data.decode("utf-8", "replace").strip()
                if u in seen: continue
                seen.add(u)
                out.append({"u": u, "x": (q.rect.left + q.rect.width / 2) / sc * S, "y": (q.rect.top + q.rect.height / 2) / sc * S})
    return out


def merge_words(a, b):
    """Words of a second OCR pass that do not overlap a first-pass word."""
    out = list(a)
    for w in b:
        if any(min(w["x"] + w["w"], v["x"] + v["w"]) - max(w["x"], v["x"]) > 0.3 * min(w["w"], v["w"]) and
               min(w["y"] + w["h"], v["y"] + v["h"]) - max(w["y"], v["y"]) > 0.3 * min(w["h"], v["h"]) for v in a):
            continue
        out.append(w)
    return out


def index_columns(big, ws):
    """Index page: column strips from the header labels (ITEM NO. / NAME / PAGE), each OCR'd on its own (psm 6),
    then joined by line position."""
    ys = [w["y"] for w in ws if w["t"].upper().strip(".:") in ("ITEM", "NAME", "PAGE", "NO", "HO", "KO")]
    if len(ys) < 4: return []
    hy = sorted(ys)[len(ys) // 2]
    band = big.crop((0, hy - 25, big.width, hy + 50)).point(lambda v: 255 if v > 120 else 0)
    heads = []
    with tempfile.NamedTemporaryFile(suffix=".png") as f:
        band.save(f.name)
        for w in words(f.name, "6"):
            t = w["t"].upper().strip(".:,")
            role = ("code" if re.match(r"^[I1T|]?T?EM$", t) else "name" if re.search(r"AME$", t) and len(t) <= 5 else
                    "page" if re.match(r"^P?AGE$", t) else None)
            if role: heads.append((role, {"x": w["x"], "y": hy}))
    heads.sort(key=lambda h: h[1]["x"])
    W = big.width
    lines = {}
    for k, (role, w) in enumerate(heads):
        x0 = w["x"] - 20
        x1 = heads[k + 1][1]["x"] - 20 if k + 1 < len(heads) else min(W, w["x"] + 260)
        if role == "page": x1 = min(x1, w["x"] + 180)
        strip = big.crop((max(0, x0), hy + 45, x1, big.height - 30)).point(lambda v: 255 if v > 150 else 0)
        strip = strip.resize((strip.width * 3 // 2, strip.height * 3 // 2), Image.LANCZOS)
        with tempfile.NamedTemporaryFile(suffix=".png") as f:
            strip.save(f.name)
            wl = {"code": "RAM-0123456789/BCDEFGHKLNPSTW", "page": "P0123456789"}.get(role)
            for v in words(f.name, "6", wl):
                lines.setdefault((k, role), []).append(dict(v, y=v["y"] * 2 / 3, x=v["x"] * 2 / 3 + x0))
    rows = []
    for k, (role, w) in enumerate(heads):
        if role != "code": continue
        grp = [j for j in range(max(0, k - 1), min(len(heads), k + 3)) if j != k]
        name_k = next((j for j in grp if heads[j][0] == "name" and (j == k + 1 or (j == k - 1 and k + 1 < len(heads) and heads[k + 1][0] == "page"))), None)
        page_k = next((j for j in grp if heads[j][0] == "page" and j > k), None)
        def by_line(key):
            ls = []
            for v in sorted(lines.get(key, []), key=lambda v: v["y"]):
                if ls and abs(ls[-1][0] - v["y"]) < 10: ls[-1][1].append(v)
                else: ls.append([v["y"], [v]])
            return [(y, " ".join(x["t"] for x in sorted(vs, key=lambda x: x["x"]))) for y, vs in ls]
        codes = by_line((k, "code"))
        names = by_line((name_k, "name")) if name_k is not None else []
        pages = by_line((page_k, "page")) if page_k is not None else []
        near = lambda ls, y: min(ls, key=lambda l: abs(l[0] - y)) if ls and min(abs(l[0] - y) for l in ls) < 14 else (0, "")
        for y, c in codes:
            pm = re.search(r"P?\s?(\d{3})\b", near(pages, y)[1])
            rows.append((c.split()[0] if c.split() else "", near(names, y)[1], int(pm.group(1)) if pm else None))
    return rows


def ocr_page(args):
    pi, path = args
    img = Image.open(path).convert("RGB")
    g = ImageOps.grayscale(img)
    big = g.resize((g.width * S, g.height * S), Image.LANCZOS)
    with tempfile.NamedTemporaryFile(suffix=".png") as f:
        big.save(f.name)
        ws = words(f.name)
        big.point(lambda v: 255 if v > 140 else 0).save(f.name)
        ws = merge_words(ws, words(f.name))
    up = [w["t"].upper() for w in ws]
    if sum(1 for i, t in enumerate(up) if t == "ITEM" and i + 1 < len(up) and re.match(r"^[NHKW]O\.?$", up[i + 1])) >= 3:
        rows = index_columns(big, ws)
        print(f"page {pi}: index {len(rows)}", flush=True)
        return {"pi": pi, "W": big.width, "index": rows, "words": [], "rereads": {}, "qr": []}
    # re-read every code-looking word from a crop (dark text) and keep the readings
    rereads = {}
    for i, w in enumerate(ws):
        if CODE_TOKEN.match(w["t"].strip(" .,:;|")):
            rereads[i] = ocr_crop(big, (w["x"], w["y"], w["x"] + w["w"], w["y"] + w["h"]),
                                  "RAM-0123456789BCDEFLSTWKRNP/")
    qr = []
    gq = ImageOps.grayscale(img)
    seen = set()
    for sc in (1, 2):
        for t in (None, 100, 150):
            b = gq if t is None else gq.point(lambda v: 255 if v > t else 0)
            if sc != 1: b = b.resize((b.width * sc, b.height * sc), Image.NEAREST)
            for q in pyzbar.decode(b):
                u = q.data.decode("utf-8", "replace").strip()
                if u in seen: continue
                seen.add(u)
                qr.append({"u": u, "x": (q.rect.left + q.rect.width / 2) / sc * S, "y": (q.rect.top + q.rect.height / 2) / sc * S})
    print(f"page {pi}: {len(ws)} words, {len(qr)} qr", flush=True)
    return {"pi": pi, "W": big.width, "words": ws, "rereads": rereads, "qr": qr}


# ------------------------------------------------------------------ parsing
def parse_index(segs):
    """Rows 'CODE NAME Pnnn' (three column groups per page)."""
    rows = []
    lines = []
    for s in sorted(segs, key=lambda s: s["y"]):
        if lines and abs(lines[-1][0] - s["y"]) < 0.6 * s["h"]: lines[-1][1].append(s)
        else: lines.append([s["y"], [s]])
    for _, ss in lines:
        txt = " ".join(s["text"] for s in sorted(ss, key=lambda s: s["x"]))
        for m in re.finditer(r"((?:R[AQ]|MM)[\w/-]*\d[\w/-]*)\s+(.+?)\s+P\s?(\d{3})\b", txt):
            rows.append((fix_code(m.group(1)), m.group(2).strip(), int(m.group(3))))
        for m in re.finditer(r"(?:^|\s)([A-Z0-9][^|]*?)\s+((?:R[AQ]|MM)[\w/-]*\d[\w/-]*)\s+P\s?(\d{3})\b", txt):
            if not re.match(r"(?:R[AQ]|MM)", m.group(1)):
                rows.append((fix_code(m.group(2)), m.group(1).strip(), int(m.group(3))))
    return rows


def side_tab(segs, W, side):
    """Vertical category tab on the page edge."""
    if side == "L": ss = [s for s in segs if s["x2"] < 170 and s["h"] > 40]
    else: ss = [s for s in segs if s["x"] > W - 200 and s["h"] > 40]
    if not ss: return ""
    xs = sorted(ss, key=lambda s: s["x"])
    col = [s for s in ss if abs(s["x"] - xs[0]["x"]) < 30]
    words_ = [re.sub(r"[^A-Z0-9.&' -]", "", s["text"].upper()).strip() for s in sorted(col, key=lambda s: -s["y"])]
    words_ = [w for w in words_ if len(w) >= 2]
    seen, out = set(), []
    for w in words_:
        if w not in seen: out.append(w); seen.add(w)
    return " ".join(out[:4])


def header_words(img_path, y):
    """Table header (white on blue): re-read the band around y from an inverted crop."""
    g = ImageOps.grayscale(Image.open(img_path))
    big = g.resize((g.width * S, g.height * S), Image.LANCZOS)
    band = ImageOps.invert(big.crop((0, max(0, y - 50), big.width, y + 90))).point(lambda v: 255 if v > 100 else 0)
    with tempfile.NamedTemporaryFile(suffix=".png") as f:
        band.save(f.name)
        return [dict(w, y=w["y"] + max(0, y - 50)) for w in words(f.name, "11")]


def parse_tables(segs, W, hdr=lambda y: []):
    """Pro line / 1.3G tables: header row with 'Item' and 'Name'."""
    out = []
    heads = [s for s in segs if re.search(r"(?i)\bItem\s*(#|No)", s["text"])]
    for h in heads:
        row = [w for s in segs if abs(s["y"] - h["y"]) < 45 for w in s["words"]] + hdr(h["y"])
        row.sort(key=lambda w: w["x"])
        cols = {}
        for i, w in enumerate(row):
            t = w["t"].lower()
            nxt = row[i + 1]["t"].lower() if i + 1 < len(row) else ""
            k = ("item" if t.startswith("item") and (nxt.startswith("#") or nxt.startswith("no") or "#" in t) else
                 "name" if t.startswith("name") else "shots" if t.startswith("shot") else "caliber" if t.startswith("calib") else
                 "perf" if t.startswith(("perform", "effect", "descr")) else "duration" if t.startswith("durat") else
                 "packing" if t.startswith("pack") else "usize" if "inch" in t else
                 "usize_mm" if "(mm" in t or t == "(mm)" else "cbm" if t.startswith("cbm") else
                 "weight" if t.startswith(("gross", "weight")) else "no" if t in ("no.", "no") and not cols else None)
            if k and k not in cols:
                cols[k] = w["x"] + w["w"] / 2 + (25 if k == "item" else 0)
        if "item" not in cols or "name" not in cols: continue
        xs = sorted(cols.items(), key=lambda kv: kv[1])
        def col_of(x):
            return min(xs, key=lambda kv: abs(kv[1] - x))[0]
        # page half this table lives in
        lo, hi = (0, W / 2) if h["x"] < W / 2 else (W / 2, W)
        codes = [s for s in segs if s["y"] > h["y"] + 20 and lo <= s["x"] < hi and col_of((s["x"] + s["x2"]) / 2) == "item"
                 and re.match(r"^(?:R[AQ]|MM)[\w/-]*\d", s["text"].split()[0] if s["text"].split() else "")]
        codes.sort(key=lambda s: s["y"])
        # title: biggest text above the header in this half
        tit = [s for s in segs if s["y2"] < h["y"] and lo <= s["x"] < hi and s["h"] > 45]
        title = " ".join(s["text"] for s in sorted(tit, key=lambda s: (round(s["y"] / 40), s["x"]))[:6]) if tit else ""
        for k, c in enumerate(codes):
            cy = (c["y"] + c["y2"]) / 2
            ny = [(o["y"] + o["y2"]) / 2 for o in codes]
            top = (cy + ny[k - 1]) / 2 if k else cy - ((ny[1] - cy) / 2 if len(ny) > 1 else 60)
            bot = (cy + ny[k + 1]) / 2 if k + 1 < len(codes) else cy + (cy - top)
            cells = {}
            for s in segs:
                if s is c or not (lo <= s["x"] < hi) or not (top <= (s["y"] + s["y2"]) / 2 < bot): continue
                cells.setdefault(col_of((s["x"] + s["x2"]) / 2), []).append(s)
            get = lambda k_: " ".join(s["text"] for s in sorted(cells.get(k_, []), key=lambda s: (s["y"], s["x"])))
            out.append({"code": fix_code(c["text"].split()[0]), "name": get("name"), "shots": get("shots"),
                        "desc": get("perf"), "duration": get("duration"), "pack": get("packing"),
                        "caliber": get("caliber"), "usize": get("usize"), "title": title,
                        "box": (c["x"], c["y"], c["x2"], c["y2"])})
    return out


def parse_cards(page, segs, W):
    ws = page["words"]
    rr = page["rereads"]
    widx = {(w["x"], w["y"]): i for i, w in enumerate(ws)}
    cards = []
    for s in segs:
        toks = s["text"].split()
        if not toks or not CODE_TOKEN.match(toks[0].strip(" .,:;|")): continue
        if len(toks) > 3: continue
        w0 = s["words"][0]
        votes = [fix_code(toks[0])] + [fix_code(v) for v in rr.get(str(widx.get((w0["x"], w0["y"]))), rr.get(widx.get((w0["x"], w0["y"])), []))]
        # name: large segment just below, left-aligned with the code
        below = [n for n in segs if 0 <= n["y"] - s["y2"] < 2.2 * s["h"] + 20 and abs(n["x"] - s["x"]) < 60
                 and n["h"] > 1.4 * s["h"] and n is not s]
        name = min(below, key=lambda n: n["y"]) if below else None
        shots = [n for n in segs if abs(n["y"] - s["y"]) < 1.2 * s["h"] and 0 < n["x"] - s["x2"] < 500 and re.search(r"(?i)shots?", n["text"])]
        gram = [n for n in segs if 0 < s["y"] - n["y2"] < 90 and abs(n["x"] - s["x"]) < 80 and re.match(r"^\d{3}\s?G$", n["text"].replace("O", "0"))]
        ytop = (name["y2"] if name else s["y2"])
        specs = [n for n in segs if 0 <= n["y"] - ytop < 260 and -40 < n["x"] - s["x"] < 700 and SPEC.match(n["text"])]
        # labels split from values: segment right after a label on the same line
        vals = []
        for sp in specs:
            vals += [n for n in segs if n not in specs and abs(n["y"] - sp["y"]) < 0.5 * sp["h"] and 0 < n["x"] - sp["x2"] < 160]
        spec_txt = " ".join(n["text"] for n in sorted(specs + vals, key=lambda n: (n["y"], n["x"])))
        bottom = max([n["y2"] for n in specs + vals] + [ytop])
        right = max([n["x2"] for n in [s] + specs + vals + ([name] if name else [])])
        cards.append({"votes": votes, "seg": s, "name_seg": name, "name": name["text"] if name else "",
                      "shots": (re.search(r"(\d+)", shots[0]["text"]).group(1) if shots and re.search(r"\d+", shots[0]["text"]) else ""),
                      "gram": gram[0]["text"].replace(" ", "") if gram else "", "spec": spec_txt,
                      "used": [s] + specs + vals + ([name] if name else []) + shots + gram,
                      "box": (s["x"], (gram[0]["y"] if gram else s["y"]), right, bottom), "desc": []})
    return cards


def name_cards(page, segs, cards):
    """Cards whose item number was not read: a large-type name with 'Unit Size:' right below it."""
    taken = {id(c["name_seg"]) for c in cards if c["name_seg"]}
    out = []
    for n in segs:
        if id(n) in taken or n["h"] < 40 or not re.search(r"[A-Za-z]{3}", n["text"]): continue
        if SPEC.match(n["text"]): continue
        sp = [m for m in segs if 0 <= m["y"] - n["y2"] < 110 and abs(m["x"] - n["x"]) < 60 and SPEC.match(m["text"])]
        if not sp: continue
        above = [m for m in segs if 0 <= n["y"] - m["y2"] < 70 and abs(m["x"] - n["x"]) < 60]
        votes = [fix_code(m["text"].split()[0]) for m in above if m["text"].split()]
        specs = [m for m in segs if 0 <= m["y"] - n["y2"] < 260 and -60 < m["x"] - n["x"] < 700 and SPEC.match(m["text"])] or sp
        vals = []
        for q in specs:
            vals += [m for m in segs if m not in specs and abs(m["y"] - q["y"]) < 0.5 * q["h"] and 0 < m["x"] - q["x2"] < 160]
        shots = [m for m in above for _ in [0] if re.search(r"(?i)shots?", m["text"])]
        bottom = max(m["y2"] for m in specs + vals)
        out.append({"votes": votes, "seg": n, "name_seg": n, "name": n["text"],
                    "shots": (re.search(r"(\d+)", shots[0]["text"]).group(1) if shots and re.search(r"\d+", shots[0]["text"]) else ""),
                    "gram": "", "spec": " ".join(m["text"] for m in sorted(specs + vals, key=lambda m: (m["y"], m["x"]))),
                    "used": [n] + specs + vals + above, "box": (n["x"], n["y"] - 60, max(m["x2"] for m in [n] + specs + vals), bottom),
                    "desc": [], "by_name": True})
    return out


def card_fields(c):
    t = c["spec"]
    g = lambda pat: (re.search(pat, t, re.I).group(1).strip() if re.search(pat, t, re.I) else "")
    return {"unit_size": g(r"Unit\s*Size\s*:?\s*(.+?)(?=\s+(?:Duration|Packing|Case|C\w\we)\b|$)"),
            "duration": g(r"Duration\s*\(?s\w*\)?\s*:?\s*(\d{1,4})"),
            "pack": re.sub(r"\s", "", g(r"Packing\s*:?\s*(\d{1,3}\s*/\s*[\dlI]{1,3}(?:\s*/\s*\d{1,3})?)")).replace("l", "1").replace("I", "1"),
            "case": g(r"C\w{2}e\s*Size\s*\(?c\w*\)?\s*:?\s*>?\s*([\d.]+)")}


def assign_desc(cards, segs, W):
    used = {id(u) for c in cards for u in c["used"]}
    free = [s for s in segs if id(s) not in used and 12 <= s["h"] <= 34 and len(s["text"]) > 8
            and re.search(r"[a-z]{3}", s["text"]) and not SPEC.match(s["text"])]
    # paragraphs
    paras = []
    for s in sorted(free, key=lambda s: (s["y"], s["x"])):
        for p in paras:
            l = p[-1]
            if abs(s["x"] - p[0]["x"]) < 40 and 0 <= s["y"] - l["y2"] < 1.6 * l["h"]:
                p.append(s); break
        else:
            paras.append([s])
    for p in paras:
        x0, y0 = p[0]["x"], p[0]["y"]
        x1, y1 = max(s["x2"] for s in p), max(s["y2"] for s in p)
        best, bd = None, 1e9
        for c in cards:
            bx0, by0, bx1, by1 = c["box"]
            if (bx0 < W / 2) != (x0 < W / 2): continue          # stay on the same page of the spread
            dx = max(bx0 - x1, 0, x0 - bx1)
            dy = max(by0 - y1, 0, y0 - by1)
            dist = dx + 1.5 * dy + (300 if y1 < by0 else 0)        # text above the card is unlikely
            if dist < bd: best, bd = c, dist
        if best and bd < 700:
            best["desc"].append((y0, x0, " ".join(s["text"] for s in p)))


def best_code(votes, known, name):
    cands = [v for v in votes if ok_code(v)]
    agree = [v for v in set(cands) if cands.count(v) >= 2]
    if agree: return agree[0]                     # the card's own number, read alike twice: trusted over the index
    inidx = [v for v in cands if v in known]
    if not inidx:
        # variant lists in the index ('RA2401C', 'MM-RM1807A/B/C/D'): a reading that starts one
        for v in cands:
            pre = [k for k in known if k.split("/")[0].startswith(v) or v.startswith(k.split("/")[0][:-1] or "~")]
            if len(pre) == 1 and difflib.SequenceMatcher(None, name.upper(), known[pre[0]].upper()).ratio() > 0.6:
                return pre[0]
        return max(set(cands), key=cands.count) if cands else ""
    if name:
        return max(set(inidx), key=lambda v: difflib.SequenceMatcher(None, name.upper(), known[v].upper()).ratio() + 0.1 * inidx.count(v))
    return max(set(inidx), key=inidx.count)


def youtube(u):
    return bool(re.match(r"https?://(?:www\.|m\.)?(?:youtube\.com|youtu\.be)/", u))


_robots = {}
def allowed(u):
    host = re.sub(r"^https?://([^/]+).*", r"\1", u)
    if host not in _robots:
        try: _robots[host] = d.FETCH.allowed(u)
        except Exception: _robots[host] = False
    return _robots[host]


def tidy(s):
    s = re.sub(r"\s+", " ", s or "").strip(" .,:;|_-—'\"")
    return s


TABS = [("Pro Line", r"PRO\s*(LINE|GJ|-)|COON PRO"), ("Canister Shells", r"CANISTER|SHELL"),
        ("500G Assorted Case", r"500G ASSORTED"), ("Assortment", r"ORTMENT|ASSORT"), ("RDX Cake", r"RDX"),
        ("500G Zipper Cake", r"ZIPPER"), ("200G Cake", r"200G"), ("500G Cake", r"[05]0G CAK|500G"),
        ("Blue Series Cake", r"BLUE SERIES"), ("Silent Series Cake", r"SILENT"), ("Consumer Finale Set", r"FINALE"),
        ("Fountain", r"FOUNTAIN"), ("Novelties", r"NOVELT"), ("Helicopter", r"HELICOP"), ("Roman Candle", r"CANDLE"),
        ("Rockets", r"ROCKET"), ("Missile", r"MISSIL"), ("Smoke", r"SMOKE"), ("Sparkler", r"SPARKLER"),
        ("Parachute", r"PARACHUTE"), ("Firecracker", r"FIRECRACKER|CRACKER"), ("Generic Fireworks", r"GENERIC")]


def pro_cat(title):
    t = re.sub(r"\s+", " ", title).upper()
    if not re.search(r"PRO|1\.[34]G|14G|13G|DISPLAY", t): return ""
    kind = next((c for c, pat in (("Single Shot", r"SINGLE SHOT"), ("Close Proximity", r"CLOSE PROX"), ("Bulk Shell", r"BULK SHELL"),
                                  ("Slice Cake", r"SLICE"), ("Compound Cake", r"COMPOUND"), ("Blue Series Cake", r"BLUE SERIES"),
                                  ("RWB Series Cake", r"PATRIOTIC|RWB"), ("Display Shell", r"DISPLAY SHELL|SHELL"),
                                  ("Cake", r"CAKE")) if re.search(pat, t)), "")
    grade = "1.3G" if re.search(r"1\.?3G|PROFESSIONAL|DISPLAY", t) else "1.4G Pro Line"
    return f"{grade} {kind}".strip()


def tab_cat(t):
    t = re.sub(r"\s+", " ", t).upper()
    return next((c for c, pat in TABS if re.search(pat, t)), "")


if __name__ == "__main__":
    pdf = d.download(URL, "raccoon-2026-catalog.pdf")
    pages = json.load(open(CACHE)) if CACHE.exists() else []
    tmp = tempfile.mkdtemp(prefix="raccoon-")
    subprocess.run(["pdfimages", "-png", str(pdf), tmp + "/n"], check=True)
    imgs = sorted(glob.glob(tmp + "/n-*.png"))
    have = {p["pi"] for p in pages}
    todo = [(pi, img) for pi, img in enumerate(imgs, start=1) if pi not in have]
    if todo:
        with Pool(3) as pool:
            pages += list(pool.imap_unordered(ocr_page, todo))
        pages = json.loads(json.dumps(sorted(pages, key=lambda p: p["pi"])))
        json.dump(pages, open(CACHE, "w"))
    if any(not p.get("qr2") and "index" not in p for p in pages):
        for p in pages:
            if p.get("qr2") or "index" in p: continue
            p["qr"] += more_qr(imgs[p["pi"] - 1], p["qr"]); p["qr2"] = True
        json.dump(pages, open(CACHE, "w"))
    index, tables, cards = {}, [], []
    for p in pages:
        if "index" in p:
            for code, name, pg in p["index"]:
                code = fix_code(code)
                if ok_code(code) and name:
                    e = index.setdefault(code, {"names": [], "pages": []})
                    e["names"].append(name)
                    if pg: e["pages"].append(pg)
            continue
        segs = segments(p["words"])
        W = p["W"]
        tb = parse_tables(segs, W)
        if tb:                                   # header re-read from an inverted crop when it gives as many rows
            tb2 = parse_tables(segs, W, lambda y, _p=imgs[p["pi"] - 1]: header_words(_p, y))
            if len(tb2) >= len(tb): tb = tb2
        for t in tb:
            t["pdf_page"] = p["pi"]; tables.append(t)
        cs = [] if tb else parse_cards(p, segs, W)
        cs += [] if tb else name_cards(p, segs, cs)
        assign_desc(cs, segs, W)
        tabs = {"L": side_tab(segs, W, "L"), "R": side_tab(segs, W, "R")}
        # QR -> nearest card, greedy
        pairs = []
        for q in p["qr"]:
            for k, c in enumerate(cs):
                x0, y0, x1, y1 = c["box"]
                if (x0 < W / 2) != (q["x"] < W / 2): continue
                pairs.append((max(x0 - q["x"], 0, q["x"] - x1) + 1.3 * max(y0 - q["y"], 0, q["y"] - y1), q["u"], k))
        uu, kk = set(), set()
        for dist, u, k in sorted(pairs):
            if u in uu or k in kk or dist > 700: continue
            cs[k]["qr"] = u; uu.add(u); kk.add(k)
        for c in cs:
            c["pdf_page"] = p["pi"]
            c["tab"] = tabs["L" if c["box"][0] < W / 2 else "R"]
            # printed page number: spread = two printed pages
            cards.append(c)
    # the two indexes (by number, by name) read one item number differently now and then: same name and a
    # near-identical number -> one entry (the reading seen more often)
    norm = lambda n: re.sub(r"[^a-z0-9]", "", (n or "").lower())
    byname = {}
    for k, v in index.items():
        byname.setdefault(norm(max(set(v["names"]), key=v["names"].count)), []).append(k)
    for nm, ks in byname.items():
        if len(ks) < 2 or not nm: continue
        ks.sort(key=lambda k: -len(index[k]["names"]))
        for k in ks[1:]:
            if k in index and difflib.SequenceMatcher(None, k, ks[0]).ratio() >= 0.7:
                index[ks[0]]["names"] += index[k]["names"]; index[ks[0]]["pages"] += index[k]["pages"]
                del index[k]
    known = {k: max(set(v["names"]), key=v["names"].count) for k, v in index.items()}
    kpage = {k: max(set(v["pages"]), key=v["pages"].count) if v["pages"] else None for k, v in index.items()}
    name_code = {}
    for k, n in known.items(): name_code.setdefault(norm(n), []).append(k)
    rows, seen = [], {}
    onpage = {}
    for k, pg in kpage.items():
        if pg: onpage.setdefault((pg + 3) // 2, []).append(k)       # printed pages 19+20 = pdf spread 11
    for c in cards:
        code = best_code(c["votes"], known, c["name"])
        name = tidy(c["name"])
        if c.get("by_name") and code not in known:
            cand = [(difflib.SequenceMatcher(None, norm(name), norm(known[k])).ratio(), k) for k in onpage.get(c["pdf_page"], []) if k in known and k not in seen]
            cand = [x for x in cand if x[0] >= 0.75]
            cand += [(r_, k) for k in known if not kpage.get(k) and k not in seen
                     for r_ in [difflib.SequenceMatcher(None, norm(name), norm(known[k])).ratio()] if r_ >= 0.88]
            if not cand: continue
            code = max(cand)[1]
        if code and code not in known and len(name_code.get(norm(name), [])) == 1:
            k = name_code[norm(name)][0]
            good = [v for v in c["votes"] if ok_code(v)]
            if good.count(code) >= 2 and k not in seen:      # clear card reading: the index entry was misread
                known[code], kpage[code] = known.pop(k), kpage.pop(k)
            else:
                code = k
        if not code and not name: continue
        if not code:
            continue                                        # card without a readable item number: not kept
        if code not in known and not (re.search(r"[A-Za-z]{3,}", name) and not re.search(r"\d{3}", name)):
            continue                                        # number from an assortment contents list, no card
        f = card_fields(c)
        desc = " ".join(t for _, _, t in sorted(c["desc"]))
        qr = c.get("qr", "")
        video = qr if qr and youtube(qr) and allowed(qr) else ""
        iname = known.get(code, "")
        nm = name if (name and (not iname or difflib.SequenceMatcher(None, norm(name), norm(iname)).ratio() >= 0.85)) else (iname or name)
        r = d.row(STORE, URL, name=nm, name_index=iname, name_ocr=name,
                  brand="Monkey Mania Fireworks" if code.startswith("MM") else "Raccoon Fireworks",
                  sku=code if ok_code(code) else "", category=tab_cat(c["tab"]), shots=c["shots"],
                  duration=(f["duration"] + " s") if f["duration"] else "", description=tidy(desc), video=video,
                  pack=f["pack"], unit_size=f["unit_size"], case_size_cbm=f["case"], weight_class=c["gram"],
                  catalog_page=kpage.get(code), pdf_page=c["pdf_page"],
                  case_price="", unit_price="", price="", price_note="no price in the Raccoon 2026 catalogue")
        if qr and not video: r["video_qr"] = qr
        if code not in known: r["detail"] = "card only (item number not in the index)"
        if code in seen:                                     # same item on two pages: fill gaps only
            prev = seen[code]
            for k, v in r.items():
                if v and not prev.get(k): prev[k] = v
            continue
        seen[code] = r; rows.append(r)
    for t in tables:
        code = t["code"]
        if not ok_code(code) or code in seen: continue
        title = pro_cat(t["title"])
        if not title: continue                               # contents table of an assortment, not a product list
        dur = re.search(r"(\d+)", t["duration"])
        r = d.row(STORE, URL, name=tidy(t["name"]), brand="Raccoon Fireworks", sku=code,
                  category=title, shots=re.sub(r"\D", "", t["shots"])[:4], duration=(dur.group(1) + " s") if dur else "",
                  description=tidy(t["desc"]), video="", pack=re.sub(r"\s", "", t["pack"]), caliber=t["caliber"],
                  unit_size=t["usize"], pdf_page=t["pdf_page"], catalog_section="Pro Line / professional table",
                  case_price="", unit_price="", price="", price_note="no price in the Raccoon 2026 catalogue")
        seen[code] = r; rows.append(r)
    pagecat = {}
    for r in rows:
        if r.get("catalog_page") and r["category"]: pagecat.setdefault(r["catalog_page"], []).append(r["category"])
    for code, name in known.items():
        if code in seen: continue
        pc = pagecat.get(kpage.get(code), [])
        r = d.row(STORE, URL, name=tidy(name), brand="Monkey Mania Fireworks" if code.startswith("MM") else "Raccoon Fireworks",
                  sku=code, catalog_page=kpage.get(code), detail="index entry only (no card read)",
                  category=max(set(pc), key=pc.count) if pc else "",
                  case_price="", unit_price="", price="", price_note="no price in the Raccoon 2026 catalogue")
        seen[code] = r; rows.append(r)
    import shutil; shutil.rmtree(tmp, ignore_errors=True)
    d.write("raccoon-2026", rows)
