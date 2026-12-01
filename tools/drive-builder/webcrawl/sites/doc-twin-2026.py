"""Twin Fireworks (Frankfort IN; formerly Peak Performance, sister of the Golden Peak factory in Wanzai, Jiangxi)
2026 full catalogue PDF (A4, 140 pp., made in Canva). Twin is importer/wholesaler; its own brand is King Bird
(item numbers KBF####, KBF-xxxx); the catalogue also lists items under other numbers it carries (GP/GC/GCF/GGP
'Da Yooper', RHF, JCL, W..., T..., M..., A..., AD..., BF...) and a 'Brothers Products' chapter (Brothers
Pyrotechnics, BP####, MX###). The item number printed on each box (the King Bird boxes show 'KBF2283' etc.) is
the sku.
Read from word boxes (pdftotext -bbox; several pages print every word twice for a faux-bold effect, duplicates are
dropped). A product block = item number (large face), the name on the next line(s), then 'Packing: 4/1', 'CBM:',
'Dimensions:', 'weight/unit:', 'weight/case:' and the effect text below; the 'NN SHOTS' badge sits left of the
number. Blocks without a 'Packing:' field are not products. Mortar/rack tables (non-pyro) are read as table rows.
The alphabetical INDEX (PDF pp. 126-139: item no., name, categories, pages, NEW) gives categories (minus the
'NEW PRODUCTS'/'BROTHERS' chapter tags), the NEW flag and shots when the block has no badge; items only in the
index become rows of their own (index_only).
QR codes (pyzbar on 150-dpi page renders, a 300-dpi retry where a page has fewer codes than items; images are deleted
right after decoding, results cached in docs/twin-2026-qr.json) are paired one-to-one with the nearest items. Direct
YouTube links -> video. Short links on opn.to, eqrcode.co and eqrco.de are not followed (their robots.txt disallows
all crawlers) and are kept as video_qr; qrcode.link allows crawling, so its redirect target is read without following
it (cached in docs/twin-2026-qr-redirects.json) and a YouTube target becomes the video. Brothers items' QR codes open
firehawkfireworks.com product pages (product_page_qr). Brand: KBF.../King Bird promo numbers -> King Bird; BP/MX ->
Brothers Pyrotechnics; Twin's own accessories (TF-, TWF, mortars/racks) -> Twin Fireworks; other numbers carried by
Twin (GP, GC, GCF, GGP 'Da Yooper', RHF, JCL, T, W, M, A, AD, BF, MC ...) leave brand empty with a brand_note.
Where the product page and the index print different numbers for the same item (GGP2333/GGP2233, KBF2280/KBF228,
AD2615/GCF2303 ...) sku is the product-page number and index_number keeps the other.
No prices in the catalogue."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re, json, subprocess, tempfile, glob, shutil, collections; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d

URL = "https://twinfireworks.com/wp-content/uploads/2026/04/2026-Catalog-A4-Full-Version.pdf"
STORE = "twinfireworks.com-2026-catalog-pdf"
PDF = d.download(URL, "twin-2026.pdf")
QR_CACHE = d.DOCS / "twin-2026-qr.json"
CODE = re.compile(r"(?:[A-Z]{1,6}-?)?[A-Z]?\d{2,5}(?:[A-Z]{1,2})?(?:-\d{1,3}[A-Z]?)?|[A-Z]{2,4}-[A-Z]{2,}|[A-Z]{1,4}-[A-Z]?\d{2,5}[A-Z]?|"
                  r"KBF[A-Z]*-?[A-Z]+|TF-[A-Z]+|M-T\d+|MFR[\d.]+(?:-\d+)?|M[\d.]+|\d{4}-\d{2}|\d{4}[A-Z]")
FIELD = re.compile(r"^(Packing|CBM|Dimensions|Length|weight/\s?unit|weight/\s?case)\s*:", re.I)
CHAPTERS = {}


def dedupe(words):
    """Faux-bold pages print each word two or three times, ~4 pt apart vertically and in two sizes (one layer splits
    'red,' into 'red' ','). Keep one layer: the smaller face, and the longer token where two start at the same x."""
    kept = []
    for w in sorted(words, key=lambda w: (round(w[3] - w[1], 1), -len(w[4]))):
        dup = False
        for k in kept:
            if abs(k[0] - w[0]) < 1.5 and abs(k[1] - w[1]) < 9 and (k[4] == w[4] or k[4].startswith(w[4]) or (k[3] - k[1]) < (w[3] - w[1]) - 1):
                dup = True; break
        if not dup: kept.append(w)
    return sorted(kept, key=lambda w: (w[1], w[0]))


pages = [(wd, dedupe(ws)) for wd, ws in d.bbox_pages(PDF)]
ptext = [" ".join(w[4] for w in ws) for _, ws in pages]

# ---------------------------------------------------------------- contents: chapter number -> name
t5 = subprocess.run(["pdftotext", "-layout", "-f", "5", "-l", "5", str(PDF), "-"], capture_output=True, text=True).stdout
for m in re.finditer(r"^\s*(\d{1,2})\s+([A-Z][A-Z0-9 &/,-]+?)\s*pg\.\s*\d+", t5, re.M):
    CHAPTERS[int(m.group(1))] = re.sub(r"\s+", " ", m.group(2)).strip()

# ---------------------------------------------------------------- index pages
index = collections.OrderedDict()
idx_pages = [i for i, t in enumerate(ptext) if "INDEX" in t and len(re.findall(r"\bKBF\d{4}\b", t)) > 10]
CATWORDS = re.compile(r"CAKES|ARTILLERY|FOUNTAINS|SPARKLERS|RACKS|ROCKETS|NOVELTIES|ASSORTMENT|FIRECRACKERS|SMOKE|"
                      r"SPINNERS|ROMAN|SATURN|SHOW TO GO|NON-PYRO|PROMO|CELEBRATION|GENDER|BROTHERS|NEW PRODUCTS")
for pi in idx_pages:
    width, words = pages[pi]
    words = [w for w in words if 40 < w[1] < 800 and w[4] not in ("INDEX", "TWINFIREWORKS")]
    lines = [(y, l) for y, l in d.lines_of(words, ytol=2) if " ".join(w[4] for w in l) != "It’s all about Fireworks"]
    starts = collections.Counter(round(l[0][0]) for _, l in lines if CODE.fullmatch(l[0][4]) and len(l) > 2)
    x_code = starts.most_common(1)[0][0]
    # name column: second word of code lines; category column: leftmost x where a category word starts after a gap
    x_name = collections.Counter(round(l[1][0]) for _, l in lines if abs(l[0][0] - x_code) < 6 and len(l) > 2).most_common(1)[0][0]
    catx = collections.Counter()
    for _, l in lines:
        for k, w in enumerate(l):
            if CATWORDS.match(w[4]) and w[0] > x_name + 100 and (k == 0 or w[0] - l[k - 1][2] > 8): catx[round(w[0] / 3) * 3] += 1
    x_cat = min(x for x, n in catx.items() if n >= 3)
    pgx = collections.Counter(round(w[0] / 3) * 3 for _, l in lines for w in l if re.fullmatch(r"\d{1,3},?", w[4]) and w[0] > x_cat + 60)
    x_pg = min(x for x, n in pgx.items() if n >= 3)

    def col(w):
        if w[0] >= x_pg - 6: return "pg"
        if w[0] >= x_cat - 6: return "cat"
        if abs(w[0] - x_code) < 10: return "code"
        return "name"
    recs = []
    for y, l in lines:
        nm = [w for w in l if col(w) == "name"]
        if nm and not all(re.fullmatch(r"ST|ND|RD|TH|[A-Z#]", w[4]) for w in nm):
            recs.append(dict(y=y, code=[], name=[], cat=[], pg=[], new=False, closeout=False, sup=""))
    for y, l in lines:
        r = min(recs, key=lambda r: (abs(r["y"] - y), r["y"]))
        if abs(r["y"] - y) > 16: continue
        for w in l:
            c, t = col(w), w[4]
            if c == "pg" and t in ("NEW", "CLOSEOUT"): r["new" if t == "NEW" else "closeout"] = True
            elif c == "pg": r["pg"].append(t)
            elif c == "cat": r["cat"].append((y, w[0], t))
            elif c == "code": r["code"].append((y, t))
            elif r["y"] == y: r["name"].append(t)
            elif re.fullmatch(r"ST|ND|RD|TH", t): r["sup"] = t                  # superscript '21ST', '4TH'
    for r in recs:
        if not r["code"]: continue
        parts = [t for _, t in sorted(r["code"])]
        code = parts[0]
        for t in parts[1:]: code += ("" if code.endswith("-") else " ") + t
        cat = " ".join(t for _, _, t in sorted(r["cat"]))
        name = " ".join(r["name"])
        mm = re.match(r"(.+?SHOTS)\s+(\d+ ?G (?:VALUE )?CAKES)$", name)     # category glued to the name column
        if mm: name, cat = mm.group(1), mm.group(2) + (" " + cat if cat else "")
        if r["sup"]: name = re.sub(r"\b(\d+) (?=[A-Z])", lambda m: m.group(1) + r["sup"] + " ", name, count=1)
        cats = [c.strip() for c in cat.split(",") if c.strip()]
        index.setdefault(code, []).append(dict(name=name, cats=cats, pages=re.findall(r"\d+", " ".join(r["pg"])),
                                               new=r["new"], closeout=r["closeout"], pdf_page=pi + 1))

# ---------------------------------------------------------------- product blocks
KNOWN = set(index)
H = lambda w: w[3] - w[1]
BANNER = set("500G 200G 350G 500 200 350 G GRAM CAKE CAKES NEW PRODUCTS 2026 VALUE SHOW TO GO SHOTS TWINFIREWORKS BACK IN STOCK "
             "ARTILLERY FOUNTAINS NOVELTIES FIRECRACKERS SPARKLERS ROCKETS & MISSILES ROMAN CANDLES SATURN SMOKE PARACHUTE "
             "PARACHUTES FIRECRACKER MISSILE CANDLE SPINNERS FLYERS CELEBRATION GENDER REVEAL BROTHERS NON-PYRO RACKS TUBES ASSORTMENTS ASSORTMENT".split())
DIMLIKE = re.compile(r"^[\(\d⅛¼⅜½⅝¾⅞]|^(?:Ind|Brick|box|pack|base|tube|Case|Unit|top|bottom|square|fan)\b.*\d", re.I)


def segments(words, gap=8):
    out = []
    for y, l in d.lines_of(words):
        cur = [l[0]]
        for w in l[1:]:
            if w[0] - cur[-1][2] > max(gap, 0.45 * H(w)) or abs(H(w) - H(cur[-1])) > 3.5: out.append(cur); cur = [w]
            else: cur.append(w)
        out.append(cur)
    return [dict(x0=c[0][0], x1=c[-1][2], y=min(w[1] for w in c), h=max(H(w) for w in c), t=" ".join(w[4] for w in c), ws=c)
            for c in out]


def head_code(ws, k):
    """Item number at words[k]: 'KBF2328'; '10KBF2303-8' (shots badge glued on) -> ('KBF2303-8', '10');
    'KBF-' + 'T5507' split in two words."""
    t = ws[k][4]
    if t in KNOWN: return t, ""
    if k + 1 < len(ws) and abs(ws[k + 1][1] - ws[k][1]) < 3:
        if t.endswith("-") and t + ws[k + 1][4] in KNOWN: return t + ws[k + 1][4], ""
        if t + " " + ws[k + 1][4] in KNOWN: return t + " " + ws[k + 1][4], ""            # 'KBF-PB BALLOON'
        if t + ws[k + 1][4] in KNOWN: return t + ws[k + 1][4], ""                        # 'TWF' 'TOTE'
    if k > 0 and abs(ws[k - 1][1] - ws[k][1]) < 3 and (ws[k - 1][4] + t in KNOWN or ws[k - 1][4] + " " + t in KNOWN): return None, ""
    m = re.fullmatch(r"(\d{1,4})([A-Z].*)", t)
    if m and m.group(2) in KNOWN: return m.group(2), m.group(1)
    if CODE.fullmatch(t) and re.search(r"\d{3}", t) and re.match(r"[A-Z]", t) and not re.fullmatch(r"\d+S", t): return t, ""
    return None, ""


DIMVOCAB = set("brick ind top bottom length fan cake square base tube case unit box pack diameter ind. x".split())
DIMWORD = lambda t: bool(re.fullmatch(r"""[\d.,⅛¼⅜½⅝¾⅞"”“'’()\-:;x×X/]+""", t) or re.match(r"[x(]?\d", t)
                         or re.sub(r"[():;,.]", "", t).lower() in DIMVOCAB)


def dims(v):
    """Keep the size tokens; stop at the first word of effect text that was printed on the same line."""
    out = []
    for t in v.split():
        if not DIMWORD(t): break
        out.append(t)
    return " ".join(out).rstrip(";,")


def wt(v):
    m = re.match(r"([\d.,]+\s*(?:LBS?|lbs?|KGS?)?)(?:\s*;\s*IND\s*:?\s*[\d.]+\s*LBS?)?", v.replace("lBS", "LBS"))
    return m.group(0).strip() if m else ""


blocks = []
for pi, (width, words) in enumerate(pages):
    if pi < 5 or pi in idx_pages or not words: continue
    if not any(w[4].startswith("Packing") for w in words): continue
    segs = segments([w for w in words if w[1] < 800])
    fsegs = [s for s in segs if FIELD.match(s["t"]) or re.match(r"Ind\.?\s*:", s["t"])]
    for f in fsegs:                     # effect text set right after a value on the same line becomes its own segment
        ws = f["ws"]
        k = next((n for n, w in enumerate(ws) if ":" in w[4]), 0) + 1          # first word after the label
        if re.match(r"Length", f["t"], re.I):
            m = re.match(r"\s*[\d.]+\s*(?:feet|ft|meters?|m|inch(?:es)?)(?:\s+or\s+[\d.]+\s*(?:feet|ft|meters?|m|inch(?:es)?))?",
                         " ".join(w[4] for w in ws[k:]))
            k += len(m.group(0).split()) if m else 0
            ok = lambda t: False
        elif re.match(r"(Packing|CBM)", f["t"], re.I): ok = lambda t: re.fullmatch(r"[\d/.*]+", t)
        elif re.match(r"weight", f["t"], re.I): ok = lambda t: re.fullmatch(r"[\d.,]+(?:LBS?)?|LBS?|lBS|lbs?|;|IND:?|[\d.]+LBS", t, re.I)
        else: ok = lambda t: DIMWORD(t) or t.endswith(":")
        while k < len(ws) and ok(ws[k][4]): k += 1
        if 0 < k < len(ws):
            rest = ws[k:]
            f["ws"] = ws[:k]; f["t"] = " ".join(w[4] for w in ws[:k]); f["x1"] = ws[k - 1][2]
            segs.append(dict(x0=rest[0][0], x1=rest[-1][2], y=min(w[1] for w in rest), h=max(H(w) for w in rest),
                             t=" ".join(w[4] for w in rest), ws=rest))
    heads = []
    for k, w in enumerate(words):
        code, badge = head_code(words, k)
        if not code or H(w) < 13: continue
        # a code-like word inside a name line ('JUMBO M-8000 CRACKER') is not an item number
        if code not in KNOWN and any(abs(v[1] - w[1]) < 3 and 0 <= w[0] - v[2] < 15 for v in words): continue
        if not any(-5 < f["y"] - w[1] < 200 and -230 < f["x0"] - w[0] < 220 for f in fsegs if f["t"].startswith("Packing")): continue
        heads.append(dict(w=w, code=code, badge=badge, x=w[0], y=w[1], h=H(w)))
    # a 'code-like' word right under another heading in the same face is part of the name ('AK47', 'M-100')
    heads = [h for h in heads if not any(g is not h and abs(g["x"] - h["x"]) < 10 and 0 < h["y"] - g["y"] < 60 for g in heads)
             or h["code"] in KNOWN and not any(g is not h and g["code"] in KNOWN and abs(g["x"] - h["x"]) < 10 and 0 < h["y"] - g["y"] < 45 for g in heads)]
    if not heads: continue
    stop_y = min([w[1] for w in words if w[4] == "Historical"] + [1e9])
    used = set()
    for h in heads: h.update(f=[], name=[])
    # field stacks (Packing / CBM / Dimensions / weights, one under the other; two fields may share a line) are paired
    # one-to-one with item numbers, cheapest pairs first: a stack sits below its number, from ~200 pt left to ~200 pt right
    stacks = []
    for f in sorted(fsegs, key=lambda f: (f["y"], f["x0"])):
        st = next((st for st in stacks if (0 < f["y"] - st[-1]["y"] < 22 and abs(f["x0"] - st[0]["x0"]) < 8) or
                   any(abs(f["y"] - m["y"]) < 3 and 0 < f["x0"] - m["x1"] < 60 for m in st)), None)
        if st: st.append(f)
        else: stacks.append([f])
    for st in [st for st in stacks if not any(f["t"].startswith("Packing") for f in st)]:
        others = [o for o in stacks if o is not st and any(f["t"].startswith("Packing") for f in o)]
        if not others: continue
        o = min(others, key=lambda o: abs(o[0]["x0"] - st[0]["x0"]) + abs(o[-1]["y"] - st[0]["y"]))
        if abs(o[-1]["y"] - st[0]["y"]) < 60: o.extend(st); stacks.remove(st)
    pairs = []
    for st in stacks:
        y0, x0 = min(f["y"] for f in st), min(f["x0"] for f in st)
        for h in heads:
            if -5 < y0 - h["y"] < 200 and -230 < x0 - h["x"] < 220:
                pairs.append((abs(x0 - h["x"]) + 0.6 * abs(y0 - h["y"]), id(st), id(h), st, h))
    taken_s, taken_h = set(), set()
    for _, si, hi, st, h in sorted(pairs, key=lambda p: p[0]):
        if si in taken_s or hi in taken_h: continue
        taken_s.add(si); taken_h.add(hi)
        h["f"] = list(st); used.update(id(f) for f in st)
    # value lines that wrap under 'Dimensions:' / 'Ind:'
    for h in heads:
        for f in sorted(h["f"], key=lambda f: f["y"]):
            if not re.match(r"(Dimensions|Ind)", f["t"], re.I): continue
            cont = [s for s in segs if id(s) not in used and 0 < s["y"] - f["y"] < 14 and abs(s["x0"] - f["x0"]) < 8 and DIMLIKE.match(s["t"])]
            for s in cont[:1]: f["t"] += " " + s["t"]; used.add(id(s))
    for h in heads:
        if not h["f"]: continue
        y_f = min(f["y"] for f in h["f"])
        for s in segs:
            if id(s) in used or not (h["y"] - 2 <= s["y"] < max(y_f - 1, h["y"] + 40)) or abs(s["h"] - h["h"]) > 4.5: continue
            if FIELD.match(s["t"]): continue
            follows = any(abs(n[0] - s["y"]) < 3 and 0 <= s["x0"] - n[2] < 25 for n in h.get("nx", []))
            if abs(s["x0"] - h["x"]) < 10 or follows or (s["y"] - h["y"] < 3 and 0 <= s["x0"] - h["w"][2] < 25):
                h.setdefault("nx", []).append((s["y"], s["x0"], s["x1"]))
                if abs(s["y"] - h["y"]) < 3 and s["x0"] <= h["x"] + 1:          # the heading's own segment
                    rest = [w for w in s["ws"] if w[0] > h["w"][2] - 1]
                    if rest: h["name"].append((round(s["y"]), s["x0"], " ".join(w[4] for w in rest)))
                else:
                    h["name"].append((round(s["y"]), s["x0"], s["t"]))
                used.add(id(s))
        for s in segs:
            if abs(s["y"] - h["y"]) < 3 and s["x0"] <= h["x"] + 1 <= s["x1"]: used.add(id(s))
        h["last_f"] = max(f["y"] for f in h["f"])
        h["fx0"] = min(f["x0"] for f in h["f"]); h["fx1"] = max(f["x1"] for f in h["f"])
        h["desc"] = []
    live = [h for h in heads if h["f"]]
    for h in live:                      # effect text printed beside the fields (firecrackers, shells with long lists)
        y_f = min(f["y"] for f in h["f"])
        for s in segs:
            if id(s) in used or not (h["y"] - 30 <= s["y"] <= h["last_f"] + 2) or not (h["fx1"] + 2 < s["x0"] < h["fx1"] + 120): continue
            if s["y"] < y_f - 12 and s["x0"] < h["x"] + 60: continue
            if any(g is not h and g["fx0"] - 10 <= s["x0"] <= g["fx1"] and g["last_f"] + 2 >= s["y"] >= min(f["y"] for f in g["f"]) - 2 for g in live): continue
            if s["y"] < y_f - 2 and any(g is not h and g["last_f"] < s["y"] < g["last_f"] + 70 and g["fx0"] - 90 <= s["x0"] <= g["fx1"] + 20 for g in live): continue
            if FIELD.match(s["t"]) or all(t in BANNER or re.fullmatch(r"\d{1,4}", t) for t in s["t"].split()): continue
            h["desc"].append(s); used.add(id(s))
    # effect text: every other segment below some block's fields goes to the block nearest in x (then y)
    for s in segs:
        if id(s) in used or s["y"] >= stop_y or s["y"] > 790: continue
        toks = re.sub(r"[,!]", " ", s["t"]).split()
        if all(t in BANNER or re.fullmatch(r"\d{1,3}", t) for t in toks): continue
        c = [h for h in live if h["last_f"] < s["y"] < h["last_f"] + 230]
        if not c: continue
        cx = (s["x0"] + s["x1"]) / 2
        hh = min(c, key=lambda h: (0 if h["fx0"] - 90 <= cx <= h["fx1"] + 60 else 1, abs(cx - (h["fx0"] + h["fx1"]) / 2) + 0.4 * (s["y"] - h["last_f"])))
        if not (hh["fx0"] - 200 <= cx <= hh["fx1"] + 160): continue
        hh["desc"].append(s)
    for h in live:
        desc, prev = [], h["last_f"]
        for s in sorted(h["desc"], key=lambda s: (round(s["y"]), s["x0"])):
            if s["y"] - prev > (48 if not desc else 40): break
            desc.append(s["t"]); prev = s["y"]
        ftxt = " ".join(f["t"] for f in sorted(h["f"], key=lambda f: f["y"]))
        g = lambda rx: (re.search(rx, ftxt, re.I) or [None, ""])[1].strip()
        dtxt = re.sub(r"\s+", " ", " ".join(desc)).strip()
        dtxt = re.sub(r"([,;])(?:\s*\1)+", r"\1", re.sub(r"\s+([,;.!?])", r"\1", dtxt))    # 'red, , white' (faux-bold layers)
        dur = re.search(r"Duration\s*:?\s*([\d.]+(?:\s*[-–]\s*[\d.]+)?)\s*(sec|second|min|minute)s?\.?", dtxt + " " + ftxt, re.I)
        shots = h["badge"]
        if not shots:
            for w in words:
                if re.fullmatch(r"\d{1,4}", w[4]) and w[2] <= h["x"] + 2 and h["x"] - w[0] < 90 and abs(w[1] - h["y"]) < 30 and \
                        any(s[4] == "SHOTS" and 0 < s[1] - w[1] < 40 and abs(s[0] - w[0]) < 30 for s in words):
                    shots = w[4]
        name = " ".join(t for _, _, t in sorted(h["name"]))
        if h["code"].endswith(name.split(" ")[0]) and " " in name: name = name.split(" ", 1)[1]     # 'KBF-' 'T5507' / 'DAY TIME..'
        blocks.append(dict(code=h["code"], name=name, shots=shots,
                           pack=g(r"Packing\s*:\s*([\d/]+(?:\s*\*\s*[\d/]+)?)"), cbm=g(r"CBM\s*:\s*([\d.]+)"),
                           dimensions=dims(g(r"Dimensions\s*:\s*(.+?)(?=\s*(?:weight/|CBM|Packing|Length\s*:|\bInd\.?\s*:)|$)")),
                           length=g(r"Length\s*:\s*(.+?)(?=\s*(?:weight/|CBM|Packing|Dimensions)|$)"),
                           ind_size=dims((re.search(r"\bInd\.?\s*:\s*(.+?)(?=\s*(?:weight/|CBM|Packing|Dimensions)|$)", ftxt) or [None, ""])[1]),
                           weight_unit=wt(g(r"weight/\s?unit\s*:\s*(.+?)(?=\s*(?:weight/|Ind|Dimensions)|$)")),
                           weight_case=wt(g(r"weight/\s?case\s*:\s*(.+?)(?=\s*(?:weight/|Ind|Dimensions|Duration)|$)")),
                           duration=(re.sub(r"\s*[-–]\s*", "-", dur.group(1)) + (" min" if dur.group(2).lower().startswith("min") else " s")) if dur else "",
                           description=dtxt[:800], pdf_page=pi + 1, hx=h["x"], hy=h["y"], qr=[]))
print(f"blocks {len(blocks)}")

# ---------------------------------------------------------------- QR codes (rendered pages, cached)
try: qr_cache = json.loads(QR_CACHE.read_text())
except Exception: qr_cache = {}


def decode_pages(pnos, dpi):
    """Render the pages one at a time (grey PNG in a temp dir, deleted right after) and decode the QR codes."""
    from PIL import Image
    from pyzbar import pyzbar
    out = {}
    tmp = tempfile.mkdtemp(prefix="twin-qr-")
    try:
        for p in pnos:
            subprocess.run(["pdftoppm", "-r", str(dpi), "-gray", "-f", str(p), "-l", str(p), "-png", str(PDF), tmp + "/p"], check=True)
            for f in glob.glob(tmp + "/p*.png"):
                im = Image.open(f)
                found = {}
                for thr in (None, 100, 160):
                    b = im if thr is None else im.point(lambda v, t=thr: 255 if v > t else 0)
                    for q in pyzbar.decode(b, symbols=[pyzbar.ZBarSymbol.QRCODE]):
                        r = q.rect; sc = 72 / dpi
                        found.setdefault(q.data.decode("utf-8", "replace"), [r.left * sc, r.top * sc, (r.left + r.width) * sc, (r.top + r.height) * sc])
                im.close()
                __import__("os").unlink(f)
                out[str(p)] = [dict(data=k, rect=v) for k, v in found.items()]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return out


if not qr_cache.get("_v2"):
    if not any(k.isdigit() for k in qr_cache): qr_cache.update(decode_pages(range(1, len(pages) + 1), 150))
    # second pass at 300 dpi where a page has fewer decoded codes than items
    per_page = collections.Counter(b["pdf_page"] for b in blocks)
    retry = [p for p, n in per_page.items() if len(qr_cache.get(str(p), [])) < n]
    for p, qs in decode_pages(retry, 300).items():
        have = {q["data"] for q in qr_cache.get(p, [])}
        qr_cache.setdefault(p, []).extend(q for q in qs if q["data"] not in have)
    qr_cache["_v2"] = True
    QR_CACHE.write_text(json.dumps(qr_cache))
n_qr = 0
for p, qs in qr_cache.items():
    if not p.isdigit(): continue
    bl = [b for b in blocks if b["pdf_page"] == int(p)]
    n_qr += len(qs)
    # one QR per item: the QR sits beside its item (left of the fields, or at the far side of the row); cheapest pairs first
    pairs = []
    for qi, q in enumerate(qs):
        cx, cy = (q["rect"][0] + q["rect"][2]) / 2, (q["rect"][1] + q["rect"][3]) / 2
        for bi, b in enumerate(bl):
            dist = ((cx - b["hx"]) ** 2 + (cy - b["hy"] - 50) ** 2) ** .5
            if dist < 300 or dist < 450 and abs(cy - b["hy"] - 30) < 70: pairs.append((dist, qi, bi))
    tq, tb = set(), set()
    for dist, qi, bi in sorted(pairs):
        if qi in tq or bi in tb: continue
        tq.add(qi); tb.add(bi); bl[bi]["qr"].append(qs[qi]["data"])
print(f"qr codes {n_qr}, assigned {sum(len(b['qr']) for b in blocks)}")

# ---------------------------------------------------------------- QR short links
# opn.to, eqrcode.co and eqrco.de disallow all crawlers in robots.txt: not followed (kept as video_qr). qrcode.link
# allows it: its redirect target is read without following it (one polite request per link, cached).
REDIR_CACHE = d.DOCS / "twin-2026-qr-redirects.json"
try: redir = json.loads(REDIR_CACHE.read_text())
except Exception: redir = {}


class _NoRedirect(__import__("urllib.request").request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k): return None


def resolve(u):
    import urllib.request, urllib.error, time
    if u in redir: return redir[u]
    if not d.FETCH.allowed(u): return None
    time.sleep(1.2)
    req = urllib.request.Request(u, headers={"User-Agent": d.USER_AGENT})
    try:
        r = urllib.request.build_opener(_NoRedirect).open(req, timeout=30); loc = ""
    except urllib.error.HTTPError as e:
        if e.code in (401, 403, 429): raise d.Blocked(f"{u} answered {e.code}")
        loc = e.headers.get("Location", "") if 300 <= e.code < 400 else ""
    redir[u] = loc
    REDIR_CACHE.write_text(json.dumps(redir, indent=0))
    return loc


for b in blocks:
    out = []
    for q in b["qr"]:
        if "qrcode.link/" in q:
            try: loc = resolve(q)
            except d.Blocked as e: print("stop:", e); loc = None
            b.setdefault("qr_redirect", {})[q] = loc or ""
            if loc and re.search(r"(?:youtube\.com|youtu\.be)/", loc): out.append(loc); continue
        out.append(q)
    b["qr"] = out

# ---------------------------------------------------------------- rows
def norm(t): return re.sub(r"[^A-Z0-9]", "", t.upper().replace("&", "AND"))


def strip_shots(t): return re.sub(r"\s+\d[\d,]*\s*SHOTS?(?:\s+(?:ASSORTMENT|MIRACLE|4 PACK))?$", "", t).strip()


def tcase(t):
    keep = {"USA", "UFO", "U.F.O.", "M.O.B.", "M.A.G.A.", "V.I.P.", "AK47", "KBF", "II", "III", "D", "BBQ", "TNT"}
    return " ".join(w if w in keep or re.search(r"\d", w) and not re.fullmatch(r"\d+(?:ST|ND|RD|TH|S)", w)
                    else w[:1].upper() + w[1:].lower() if not w.startswith("(") else "(" + w[1:2].upper() + w[2:].lower()
                    for w in t.split())


# one block can carry several numbers: 'KBF5025R-50 (red) KBF5025W-50 (white) KBF2025B-50 (blue) SKY LANTERN- RED, WHITE, BLUE'
expanded = []
for b in blocks:
    multi = re.findall(r"([A-Z]{2,}[\w-]*\d[\w-]*)\s*\((\w+)\)", b["code"] + " " + b["name"])
    if len(multi) > 1:
        base = re.sub(r"^(?:[A-Z]{2,}[\w-]*\d[\w-]*\s*\(\w+\)\s*)+", "", b["code"] + " " + b["name"]).strip()
        base = re.sub(r"[-\s]+(?:RED|WHITE|BLUE)(?:,\s*(?:RED|WHITE|BLUE))*$", "", base).strip(" -")
        for code, colour in multi:
            nb = dict(b, code=code, name=f"{base} {colour.upper()}", qr=list(b["qr"]))
            if code not in KNOWN:
                alt = [k for k in KNOWN if k[-5:] == code[-5:] and k[:3] == code[:3] and len(k) == len(code)]
                if len(alt) == 1: nb.update(code=alt[0], sku_printed=code)
            expanded.append(nb)
    else:
        expanded.append(b)
blocks = expanded

# merge the same item printed twice (NEW PRODUCTS chapter + its category chapter); the same number on two different
# products (GCF2303 'Brew Crew' / 'Flash Assortment') stays two rows
items = []
for b in blocks:
    same = [it for it in items if it["code"] == b["code"] and (not it["name"] or not b["name"] or
                                                             set(norm(it["name"])[:5] for _ in [0]) & {norm(b["name"])[:5]} or
                                                             len(set(it["name"].split()) & set(b["name"].split())) >= 1)]
    if same:
        it = same[0]
        it["pdf_pages"].append(b["pdf_page"])
        for k, v in b.items():
            if k == "qr":
                for q in v:
                    if q not in it["qr"]: it["qr"].append(q)
            elif not it.get(k) and v: it[k] = v
    else:
        items.append(dict(b, pdf_pages=[b["pdf_page"]]))

# index entries for each item: by number, else by name (the index sometimes prints another number for the same item)
idx_used = set()
for it in items:
    cands = [(it["code"], k, e) for k, e in enumerate(index.get(it["code"], []))]
    if len(cands) > 1:
        cands = [c for c in cands if norm(strip_shots(c[2]["name"]))[:6] == norm(it["name"])[:6]] or cands[:1]
    if not cands and it["name"]:
        nn = norm(it["name"])
        cands = [(code, k, e) for code, es in index.items() for k, e in enumerate(es)
                 if (norm(strip_shots(e["name"])) == nn or len(nn) >= 8 and norm(e["name"]).startswith(nn)) and (code, k) not in idx_used]
        if cands: it["index_number"] = cands[0][0]
    it["ix"] = cands[0][2] if cands else None
    if cands: idx_used.add(cands[0][:2])
for code, es in index.items():
    for k, e in enumerate(es):
        if (code, k) in idx_used: continue
        # index-only item (mortars / racks tables, promotional items without a 'Packing' block): row from the index
        items.append(dict(code=code, name="", shots="", pack="", cbm="", dimensions="", length="", ind_size="", weight_unit="",
                          weight_case="", duration="", description="", pdf_page=None, pdf_pages=[], qr=[], ix=e, index_only=True))

# table rows on the non-pyro pages ('M3  3"  1/1  0.025 ...'): packing / CBM / weights where printed
tbl = {}
for pi in range(5, len(pages)):
    if pi in idx_pages: continue
    t = subprocess.run(["pdftotext", "-layout", "-f", str(pi + 1), "-l", str(pi + 1), str(PDF), "-"], capture_output=True, text=True).stdout
    if "Product ID" not in t: continue
    for ln in t.split("\n"):
        m = re.match(r"\s*(\S+)\s{2,}(.*)$", ln)
        if m and m.group(1) in KNOWN:
            cells = re.split(r"\s{2,}", m.group(2).strip())
            tbl[m.group(1)] = dict(cells=cells, pdf_page=pi + 1)

KB = re.compile(r"^(?:KBF|KINGBIRD|LGKINGBIRD|SMKINGBIRD)")
CATFIX = {"200 G CAKES": "200G CAKES", "SMOKE & PARACHUTE": "SMOKE & PARACHUTES", "SATURN MISSILE": "SATURN MISSILES",
          "PROMO ITEMS": "PROMOTIONAL ITEMS", "ASSORTMENT": "ASSORTMENTS", "CELEBRATION": "CELEBRATION/GENDER REVEAL",
          "GENDER REVEAL": "CELEBRATION/GENDER REVEAL"}
rows = []
for it in items:
    e = it.get("ix") or {}
    code = it["code"]
    cats = []
    for c in e.get("cats", []):
        c = re.sub(r"\b(?:NEW PRODUCTS|BROTHERS)\b,?\s*", "", c).strip(" ,")
        c = CATFIX.get(c, c)
        if c and c not in cats: cats.append(c)
    new = bool(e.get("new")) or any("NEW PRODUCTS" in c for c in e.get("cats", [])) or any(p and p <= 14 for p in it["pdf_pages"])
    brothers = code.startswith(("BP", "MX")) or any("BROTHERS" in c for c in e.get("cats", []))
    brand = "King Bird" if KB.match(code) else "Brothers Pyrotechnics" if brothers else \
        "Twin Fireworks" if code.startswith(("TF-", "TWF")) or re.fullmatch(r"M[\d.]+|MFR[\d.\-]+", code) else ""
    name_raw = it["name"] or strip_shots(e.get("name", ""))
    shots = it["shots"] or (re.search(r"(\d[\d,]*)\s*SHOTS?\b", e.get("name", "")) or [None, ""])[1].replace(",", "")
    vids = [q for q in it["qr"] if re.search(r"(?:youtube\.com|youtu\.be)/", q)]
    other_qr = [q for q in it["qr"] if q not in vids and not q.startswith("https://www.firehawkfireworks.com/")]
    page_qr = [q for q in it["qr"] if q.startswith("https://www.firehawkfireworks.com/")]
    kw = dict(name=tcase(name_raw), name_raw=name_raw, brand=brand, sku=code, upcs=[], category=" / ".join(c.title() for c in cats),
              shots=shots, duration=it["duration"], description=it["description"], video=vids[0] if vids else "",
              pack=it["pack"], cbm=it["cbm"], dimensions=it["dimensions"] or it.get("length", ""), ind_size=it["ind_size"],
              weight_unit=it["weight_unit"], weight_case=it["weight_case"],
              case_price="", unit_price="", retail_price="", price="", price_note="no prices in the catalogue",
              new_2026=new, pdf_pages=it["pdf_pages"])
    if other_qr: kw["video_qr"] = other_qr
    if page_qr: kw["product_page_qr"] = page_qr
    if len(vids) > 1: kw["videos"] = vids
    if e.get("closeout"): kw["closeout"] = True
    if e.get("pages"): kw["index_pages"] = e["pages"]
    if it.get("index_number") and it["index_number"] != code: kw["index_number"] = it["index_number"]
    if it.get("sku_printed"): kw.update(sku_printed=it["sku_printed"], sku_note="catalogue prints a mistyped number; index number used")
    if not brand: kw["brand_note"] = "carried by Twin Fireworks (importer); maker/brand not named in the catalogue"
    if it.get("index_only"):
        kw["index_only"] = True
        t = tbl.get(code)
        if t:
            c = t["cells"]
            kw["pdf_pages"] = [t["pdf_page"]]
            pk = next((x for x in c if re.fullmatch(r"\d+/\d+(?:/\d+)?", x)), "")
            nums = [x for x in c[c.index(pk) + 1:] if re.fullmatch(r"[\d.]+", x)] if pk else []
            kw.update(pack=pk, cbm=nums[0] if nums else "", weight_unit=(nums[1] + " LBS") if len(nums) > 1 else "",
                      weight_case=(nums[2] + " LBS") if len(nums) > 2 else "")
    rows.append(d.row(STORE, URL, **kw))
# items missing from the index: category of the other items on the same page
for r in rows:
    if r["category"] or not r["pdf_pages"]: continue
    near = collections.Counter(o["category"] for o in rows if o["category"] and set(o["pdf_pages"]) & set(r["pdf_pages"]) and "/" not in o["category"])
    if near: r["category"] = near.most_common(1)[0][0]; r["category_note"] = "not in the index; category of the other items on its page"
print(f"items {len(rows)}, index entries {sum(len(v) for v in index.values())}, index-only {sum(1 for r in rows if r.get('index_only'))}, "
      f"video {sum(1 for r in rows if r['video'])}, video_qr {sum(1 for r in rows if r.get('video_qr'))}, new {sum(r['new_2026'] for r in rows)}")
d.write("twin-2026", rows)
