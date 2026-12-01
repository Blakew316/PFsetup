"""Megabanger 'MB NEW ITEMS-2027' catalogue PDF (40 pages; all text is converted to outlines, so there is no text
layer). Pages are rendered with pdftoppm (200 dpi) and OCR'd with tesseract (word boxes, --psm 3).
A product block = title line(s) (name, item no. 'MB-xxx', sometimes '(200G ASSORTED)'), then 'Size: ...',
'Packing: 4/1', 'Ctn Size: ...' and a small-print effect description. The 'Size:' line anchors each block; the
item number is re-read from a tight crop with a character whitelist (the condensed bold face OCRs badly in-line).
Three pages carry the name only as artwork (logo); those names were read by eye and are fixed in LOGO_NAMES.
Page 12 ('FIRECRACKERS') lists twelve roll/brick sizes as captions 'MB-S500R-RWB 32/500'; each becomes a row.
Banner over each page: '2027 NEW ITEMS' or '2026 / 2025 BEST SELLERS' (kept as catalog_section; the file holds both).
QR codes (pyzbar) point to the dqr.cn / qr14.cn QR-hosting service, not YouTube; robots.txt of that host disallows
our crawler, so the links are not followed: they are kept as video_qr and `video` stays empty.
No prices in the catalogue. brand = Megabanger."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re, csv, io, subprocess, tempfile, glob; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d
from PIL import Image, ImageOps
from pyzbar import pyzbar

URL = "https://eadn-wc04-14256058.nxedge.io/wp-content/uploads/2026/09/MB-NEW-ITEMS.pdf"
STORE = "megabangerfireworks-com-2027-new-items-pdf"
BRAND = "Megabanger"
LOGO_NAMES = {"MB-573": '8" Boomdom Max', "MB-572": '7" Boomdom XL'}     # names printed only as logo artwork
WL = "MB-0123456789ABCDEFGHIJKLNOPRSTUVWXYZ"
CODE = re.compile(r"MB-?([A-Z0-9]{2,}(?:-[A-Z0-9]+)*)")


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
        res.append({"text": " ".join(w["t"] for w in ws), "words": ws, "x": min(w["x"] for w in ws),
                    "y": min(w["y"] for w in ws), "x2": max(w["x"] + w["w"] for w in ws),
                    "y2": max(w["y"] + w["h"] for w in ws), "h": sorted(w["h"] for w in ws)[len(ws) // 2]})
    return sorted(res, key=lambda l: (l["y"], l["x"]))


def ocr_crop(gray, box, wl=WL, psm="7", pad=8):
    x0, y0, x1, y1 = box
    c = gray.crop((max(0, x0 - pad), max(0, y0 - pad), x1 + pad, y1 + pad))
    c = c.resize((c.width * 3, c.height * 3), Image.LANCZOS)
    outs = []
    for t in (None, 128, 180):
        with tempfile.NamedTemporaryFile(suffix=".png") as f:
            (c if t is None else c.point(lambda v: 255 if v > t else 0)).save(f.name)
            outs.append(subprocess.run(["tesseract", f.name, "-", "--psm", psm, "-c", "tessedit_char_whitelist=" + wl],
                                       capture_output=True, text=True).stdout.strip())
    return outs


def fix_code(c):
    c = c.replace(" ", "")
    head, _, tail = c.partition("-")
    tail = re.sub(r"(?<=\d)O|O(?=\d)", "0", tail)
    tail = re.sub(r"(?<=\d)O|O(?=\d)", "0", tail)
    return "MB-" + tail


def find_code(gray, lines):
    """Item number from the title lines: crop each word that could be (part of) the code and re-read it."""
    for l in lines:
        ws = l["words"]
        for i, w in enumerate(ws):
            t = w["t"]
            if not (re.search(r"[-–]", t) or re.match(r"(?i)^[a-z]{0,2}[mn][be8]", t) or i == len(ws) - 1): continue
            box = (w["x"], l["y"], ws[-1]["x"] + ws[-1]["w"], l["y2"])
            for o in ocr_crop(gray, box):
                m = CODE.search(o.replace(" ", ""))
                if m and re.search(r"\d", m.group(1)): return fix_code(m.group(0)), w
    for l in lines:                                    # fall back: whole title line, whitelisted
        for o in ocr_crop(gray, (l["x"], l["y"], l["x2"], l["y2"])):
            m = CODE.search(o.replace(" ", ""))
            if m and re.search(r"\d", m.group(1)): return fix_code(m.group(0)), None
    return "", None


def section(gray):
    c = ImageOps.invert(gray.crop((0, 0, gray.width, 200)))
    with tempfile.NamedTemporaryFile(suffix=".png") as f:
        c.save(f.name)
        t = subprocess.run(["tesseract", f.name, "-", "--psm", "7"], capture_output=True, text=True).stdout.upper()
    if "NEW" in t: return "2027 New Items"
    m = re.search(r"\d0(2\d)\s*BEST", t.replace(" ", ""))
    if "BEST" in t: return f"20{m.group(1)} Best Sellers" if m else "Best Sellers"
    return ""


pdf = d.download(URL, "megabanger-2027-new-items.pdf")
tmp = tempfile.mkdtemp(prefix="mb-")
subprocess.run(["pdftoppm", "-r", "200", "-png", str(pdf), tmp + "/p"], check=True)
rows, last_sec = [], ""
for pi, img in enumerate(sorted(glob.glob(tmp + "/p-*.png")), start=1):
    if _os.environ.get("MB_PAGES") and str(pi) not in _os.environ["MB_PAGES"].split(","): continue   # debugging aid
    page = Image.open(img).convert("RGB")
    gray = ImageOps.grayscale(page)
    lines = tsv(img)
    sec = section(gray) or last_sec
    last_sec = sec
    prods = []
    # ---- special page: firecracker sizes as captions under the pictures
    caps = [l for l in lines if len(re.findall(r"M[B8]-?S\d", l["text"])) >= 1 and l["h"] < 34]
    if len(caps) >= 2 and not any(re.match(r"Size", l["text"]) for l in lines):
        for l in caps:
            for o in ocr_crop(gray, (l["x"], l["y"], l["x2"], l["y2"]), wl=WL + "/ ", pad=6)[:1] + [l["text"]]:
                pairs = re.findall(r"(MB-?S\d+[A-Z]*-RWB)\s*(\d+/\d+(?:/\d+)?)", o.replace("MBS", "MB-S"))
                if pairs: break
            for code, pk in pairs:
                n = pk.split("/")[-1]
                prods.append({"code": fix_code(code), "name": f"Titanium Firecrackers {n}" if "R" in code[-6:-4] or True else "",
                              "pack": pk, "desc": "", "shots": "", "box": (l["x"], l["y"], l["x2"], l["y2"]), "notes": [],
                              "ctn": "", "size": ""})
        head = next((l for l in lines if "FIRECRACKERS" in l["text"] and l["h"] > 40), None)
        if head:
            for o in ocr_crop(gray, (head["x"], head["y"], head["x2"] + 700, head["y2"]), wl=WL + "/ "):
                m = re.search(r"(MB-?S\d+R-RWB)\s*(\d+/\d+)", o)
                if m:
                    prods.insert(0, {"code": fix_code(m.group(1)), "name": "Firecrackers 16,000 Roll", "pack": m.group(2),
                                     "desc": "", "shots": "", "box": (head["x"], head["y"], head["x2"], head["y2"]),
                                     "notes": [], "ctn": "", "size": ""})
                    break
    # ---- normal blocks anchored on 'Size:'
    anchors = [i for i, l in enumerate(lines) if re.match(r"(?i)^s[il1]ze\s*[:;]", l["text"])]
    for i in anchors:
        a = lines[i]
        # title lines: tall lines just above, left edge near the anchor's
        title, y = [], a["y"]
        for p in reversed(lines[:i]):
            if p["y2"] > y + 5 or p["h"] < 30: continue
            if y - p["y2"] > max(60, 1.2 * p["h"]): break
            if abs(p["x"] - a["x"]) > 260 and not (p["x"] < a["x"] < p["x2"]): continue
            title.insert(0, p); y = p["y"]
            if len(title) == 3: break
        code, cw = find_code(gray, title[::-1])
        print("DBG", pi, [l["text"] for l in title], code, file=sys.stderr) if _os.environ.get("MB_PAGES") else None
        tt = " ".join(l["text"] for l in title)
        if cw is not None:
            tt = " ".join(w["t"] for l in title for w in l["words"] if not (l["y"] <= cw["y"] <= l["y2"] and w["x"] >= cw["x"]))
        tt = re.sub(r"\bM[BE8]-?\S*$|\b[a-z]?m[be]-\S*", "", tt).strip(" -")
        notes = re.findall(r"\(([^)]*)\)", tt)
        name = re.sub(r"\s*\([^)]*\)\s*", " ", tt).strip()
        name = LOGO_NAMES.get(code, name if re.search(r"[A-Z]{3}", name) else "")
        # specs: the anchor line and up to two lines below
        spec = [a] + [l for l in lines[i + 1:i + 4] if l["y"] - a["y"] < 140 and re.match(r"(?i)(pack|ctn|c[il]n)", l["text"])]
        st = " ".join(l["text"] for l in spec)
        pk = re.search(r"(?i)Pack\w*\s*[:;]?\s*(\d+\s*/\s*\d+(?:\s*/\s*\d+)?)", st)
        ctn = re.search(r"(?i)C\w?n\s*Size\s*[:;]?\s*([\d.,]+)\s*cu", st)
        size = re.search(r"(?i)s[il1]ze\s*[:;]\s*(.+?)\s*(?:in\b|Pack|$)", a["text"])
        endy = max(l["y2"] for l in spec)
        desc, prev = [], endy
        for l in lines[i + 1:]:
            if l in spec or l["y"] < endy - 5: continue
            if l["h"] >= 30 or l["y"] - prev > 60 or abs(l["x"] - a["x"]) > 80: break
            desc.append(l["text"]); prev = l["y2"]
        dtext = " ".join(desc)
        sm = re.search(r"(\d+)\s*SHOTS?\b", dtext + " " + tt, re.I)
        top = title[0]["y"] if title else a["y"]
        prods.append({"code": code, "name": name, "title_ocr": tt, "pack": re.sub(r"\s", "", pk.group(1)) if pk else "",
                      "ctn": ctn.group(1) + " cu.m" if ctn else "", "size": (size.group(1) + " in") if size else "",
                      "desc": dtext, "shots": sm.group(1) if sm else "", "notes": notes,
                      "box": (a["x"], top, max(l["x2"] for l in spec), prev)})
    # QR codes -> nearest block
    for q in pyzbar.decode(page):
        cx, cy = q.rect.left + q.rect.width / 2, q.rect.top + q.rect.height / 2
        free = [p for p in prods if not p.get("video_qr")]
        if not free: break
        def dist(p):
            x0, y0, x1, y1 = p["box"]
            return max(x0 - cx, 0, cx - x1) + max(y0 - cy, 0, cy - y1) * 1.5
        best = min(free, key=dist)
        if dist(best) < 900: best["video_qr"] = q.data.decode("utf-8", "replace")
    for p in prods:
        if not p["code"] and not p["name"]: continue
        rows.append(d.row(STORE, URL, name=p["name"].title().replace('"S', '"s') if p["name"] else "", name_ocr=p.get("title_ocr", ""),
                          brand=BRAND, sku=p["code"], shots=p["shots"], pack=p["pack"], description=p["desc"],
                          carton_size=p["ctn"], unit_size=p["size"], notes=p["notes"], video="",
                          video_qr=p.get("video_qr", ""), catalog_section=sec, catalog_page=pi,
                          case_price="", unit_price="", price="", price_note="no price in the Megabanger 2027 new-items catalogue"))
d.write("megabanger-2027", rows)
