"""Schneitter Fireworks & Importing Co. (schneitterfireworks.com, St. Joseph MO), three documents, one output each:

1. doc-schneitter-2024-winter: published Google Doc "2024 Winter 1.4G Price List & Inventory List" (dated
   Dec. 13, 2024). Tables QTY. (stock on hand) | ITEM NO. | NAME | PACKING | PRICE | TOTAL; prices are NET case
   prices, F.O.B. St. Joseph MO, full cases only (before the volume discount program, 1-10% off). The doc was made
   from a PDF and some table rows are merged into one cell (several products in a row) or float as paragraphs;
   those are split at each price, the text in front of a 'qty item' pair being the wrapped start of that product's
   name. Some names are still garbled in the source (a product's name ending up on its neighbour). The doc ends with
   a "PRO LINE - FOR PROFESSIONAL USE ONLY" section (Wizard, Riakeo, Miracle, T-Sky pro items), marked
   fireworks_class = "pro-line"; T-Sky pro singles are priced each. Promotional items and apparel are skipped.
2. doc-schneitter-2026-catalog: 2026 1.4G catalog PDF (InDesign; picture tiles: name '(shots)', packing, item no.;
   a few pages are lists 'A. Name (shots)  packing  item'). No prices in the catalog.
3. doc-schneitter-2026-pro: 2026 pro-line list PDF (Excel export; item no. | name | packing; price column empty).
   All rows fireworks_class = "pro-line".

brand: from the document's own FIREWORKS BRANDS LEGEND (item-number prefix -> brand; the longest legend prefix of the
item's leading letters), or, in the pro-line sections, the section's brand (WIZARD / RIAKEO / MIRACLE / T-SKY).
Prefixes the legend calls "China Generic Item" (0, K, T, W) get no brand; the code is kept in brand_code. sku = the
item number (Schneitter is the importer; its own Danger Doll line uses DD/SCH numbers)."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d
from html.parser import HTMLParser

URL24 = ("https://docs.google.com/document/d/e/2PACX-1vRLkt4V8POb95CEymFlxtTn2zAhwVnAu2WftsJwxFADMHUO9OHS3l8AoBVBt3im4jnF7WBG_"
         "586MBbo/pub")
URL26 = "https://www.schneitterfireworks.com/_files/ugd/0a782f_46ea9f3e88e14c91983acdd96e7b14f7.pdf"
URL26P = "https://www.schneitterfireworks.com/_files/ugd/0a782f_640d633d43394c9b9c1895cdb9cfbabb.pdf"

LEGEND_2024 = {"BC": "Black Cat", "BP": "Brothers Pyrotechnics", "BS": "Bright Star (Winda)", "DD": "Danger Doll",
               "FB": "Firehawk", "IM": "Iron Man (Top Gun Fireworks)", "M": "Miracle", "MX": "Mighty Max",
               "P": "Winda", "PM": "Winda", "RK": "Riakeo Fireworks", "SCH": "Danger Doll", "TB": "Firehawk",
               "TG": "Top Gun Fireworks", "TS": "T-Sky", "VB": "Brothers Pyrotechnics",
               "0": "", "K": "", "T": "", "W": ""}                       # China generic items (Hunan/Jiangxi/Guangdong/Guangxi)
LEGEND_2026 = dict(LEGEND_2024, MC="Mecha (T-Sky)")
LEGEND_2026.pop("PM"); LEGEND_2026.pop("VB")
PRO_BRANDS = [("WIZARD", "Wizard"), ("RIAKEO", "Riakeo Fireworks"), ("MIRACLE", "Miracle"), ("T-SKY", "T-Sky")]

ITEM_RE = r"(?=[A-Z0-9\-/().]*\d)[A-Z0-9][A-Z0-9]*(?:[-/][A-Z0-9]+)*(?:\([A-Z]\))?"
PACK_RE = r"\d+(?:/\d+){1,2}"
PRICE_RE = r"\$[\d,]+\.\d\d"


def brand_of(item, legend):
    """(brand, brand_code) from the brands legend."""
    if item[:1].isdigit(): return "", "0"
    letters = re.match(r"[A-Z]*", item).group(0)
    for n in range(len(letters), 0, -1):
        if letters[:n] in legend:
            b = legend[letters[:n]]
            return b, ("" if b else letters[:n])
    return "", letters


def shots_of(name):
    m = re.search(r"(\d+)\s*(?:Shots?|Balls)\b", name, re.I) or re.search(r"\((\d+)\)\s*$", name)
    return m.group(1) if m else ""


def clean(name):
    name = re.sub(r"([a-z])- ([a-z])", r"\1\2", name)            # 'Col- or' hyphenated across lines
    return re.sub(r"\s+", " ", name).strip(" ,-")


# ------------------------------------------------------------------ 1. 2024 winter Google Doc
class _Doc(HTMLParser):
    """Flatten the published doc into ('row', cells) and ('p', text) items in reading order."""
    def __init__(self):
        super().__init__(); self.items = []; self.cell = None; self.row = None; self.depth = 0; self.para = ""
    def handle_starttag(self, t, a):
        if t == "table": self.depth += 1
        elif t == "tr" and self.depth: self.row = []
        elif t in ("td", "th") and self.depth: self.cell = []
        elif t in ("br", "p") and self.cell is not None and self.cell: self.cell.append(" ")
        elif t == "script": self.para = ""
    def handle_endtag(self, t):
        if t == "table": self.depth -= 1
        elif t in ("td", "th") and self.cell is not None and self.row is not None:
            self.row.append(re.sub(r"\s+", " ", "".join(self.cell)).strip()); self.cell = None
        elif t == "tr" and self.row is not None:
            self.items.append(("row", self.row)); self.row = None
        elif t == "p" and not self.depth:
            if self.para.strip(): self.items.append(("p", re.sub(r"\s+", " ", self.para).strip()))
            self.para = ""
    def handle_data(self, data):
        if self.cell is not None: self.cell.append(data)
        elif not self.depth: self.para += data


QI = re.compile(r"(?:^|(?<=\s))(\d{1,4})\s+((?=[A-Z0-9\-/]*[A-Z])" + ITEM_RE + r")(?=\s)")


def split_merged(text):
    """Merged-row text -> [(qty, item, name, pack, price)]: one product per price; text before a 'qty item' pair
    is the wrapped start of that product's name. A 'qty item ... pack' without a price is kept unpriced."""
    out = []
    parts = re.split("(" + PRICE_RE + ")", text)
    segs = [(parts[i], parts[i + 1] if i + 1 < len(parts) else "") for i in range(0, len(parts), 2)]
    for seg, price in segs:
        ms = [m for m in QI.finditer(seg) if re.search("[A-Z]", m.group(2))]
        if not ms: continue
        for k, m in enumerate(ms):
            end = ms[k + 1].start() if k + 1 < len(ms) else len(seg)
            body = seg[m.end():end]
            packs = list(re.finditer(r"(?:^|\s)(" + PACK_RE + r")(?=\s|,|$)", body))
            if not packs: continue
            pk = packs[-1]
            name = body[:pk.start()]
            if k == 0:
                pre = seg[:m.start()].strip()
                pre = re.sub(r"^" + re.escape(m.group(2)) + r"\s+", "", pre)       # a stray copy of the item no.
                name = pre + " " + name
            out.append((m.group(1), m.group(2), clean(name), pk.group(1), price if k == len(ms) - 1 else ""))
    return out


def read_2024():
    store = "schneitter-2024-winter-1.4g-pricelist"
    p = _Doc(); h = d.download(URL24, "schneitter-2024-winter.html").read_text(errors="replace")
    p.feed(h[h.find("<body"):])
    rows, cat, pro, pro_brand, prefix, skip, seen = [], "", False, "", "", False, set()

    def add(qty, item, name, pack, price):
        nonlocal prefix
        if prefix: name, prefix = clean(prefix + " " + name), ""
        if skip or not item or not name: return
        key = (item, name, pack, price)
        if key in seen: return
        seen.add(key)
        b, code = brand_of(item, LEGEND_2024)
        if pro and pro_brand: b, code = pro_brand, ""
        price = price.replace("$", "").replace(",", "")
        each = not re.fullmatch(PACK_RE, pack or "")
        extra = {"brand_code": code} if code else {}
        if pro: extra["fireworks_class"] = "pro-line"
        rows.append(d.row(store, URL24, name=name, brand=b, sku=item, category=cat.title(), shots=shots_of(name),
                          stock_qty=qty, pack=pack, case_price="" if each else price, unit_price=price if each else "",
                          price=price,
                          price_note=("" if not price else
                                      ("NET price EACH" if each else "NET CASE price (case pack %s)" % pack)
                                      + ", F.O.B. St. Joseph MO, Schneitter Fireworks 2024 Winter 1.4G price list"
                                        " (Dec. 13, 2024); full cases only; volume discount 1-10% not applied"
                                      + ("; pro line: 10% discount on full cases not applied" if pro else "")),
                          **extra))

    def set_cat(text):
        nonlocal cat, pro, pro_brand, prefix, skip
        t = re.sub(r"(?i),?\s*CON'?T'?D\.?|\s*CONTD", "", text).strip()
        toks = t.split()                     # 'SLICE CAKES 13 Shot Slice Cake - Blue..': heading + wrapped name start
        k = next((i for i, w in enumerate(toks) if re.search(r"[a-z]", w)), len(toks))
        if 0 < k < len(toks) and re.fullmatch(r"[\d.,\"”]+", toks[k - 1]): k -= 1
        head, rest = " ".join(toks[:k]), " ".join(toks[k:])
        if re.search(r"PRO LINE|PROFESSIONAL", head): pro = True
        for k, b in PRO_BRANDS:
            if pro and k in head: pro_brand = b
        if re.search(r"DISCOUNT - FULL CASES|^USE ONLY$|^WIZARD - RIAKEO", head): return
        cat = head.strip(" -")
        skip = bool(re.search(r"PROMOTIONAL|APPAREL", head))
        prefix = rest

    for kind, v in p.items:
        if kind == "row":
            cells = v + [""] * (6 - len(v))
            if cells[0].upper().startswith("QTY"):
                set_cat(cells[2]); continue
            if cells[1] and re.fullmatch(PRICE_RE, cells[4]):
                add(cells[0], cells[1], clean(cells[2]), cells[3], cells[4]); continue
            text = " ".join(c for c in v if c)
            if not text: continue
            if re.search(r"FIREWORKS BRANDS LEGEND", text): break
            if not cells[0] and not cells[1] and cells[2] and not any(cells[3:]) and not re.search(r"[a-z]", cells[2][:8]) \
                    and not re.search(PRICE_RE, text):
                set_cat(cells[2]); continue
            for r in split_merged(text): add(*r)
        else:
            if re.search(r"\d{1,4}\s+[A-Z0-9]", v) and re.search(PACK_RE, v):
                for r in split_merged(v): add(*r)
    d.write("schneitter-2024-winter", rows)


# ------------------------------------------------------------------ 2. 2026 1.4G catalog (picture tiles)
PACK = re.compile(r"^" + PACK_RE + r"$")
ITEM = re.compile(r"^(?=.*\d)(?=.*[A-Z])[A-Z0-9][A-Z0-9\-/().]*$")


def read_2026_catalog():
    store = "schneitter-2026-1.4g-catalog"
    pages = d.bbox_pages(d.download(URL26, "schneitter-2026-1.4g.pdf"))
    rows, seen = [], set()
    cx = lambda t: (t[0] + t[2]) / 2
    for width, words in pages:
        title = " ".join(t[4] for y, l in d.lines_of([t for t in words if t[1] < 40 and 60 < t[0] < 545]) for t in l)
        packs = [t for t in words if PACK.match(t[4]) and 60 < t[0] < 545]
        tiles, used = [], set()
        for p in packs:
            right = [t for t in words if abs(t[1] - p[1]) < 3 and 0 < t[0] - p[2] < 20 and ITEM.match(t[4])]
            if right:                       # list layout: 'A. Name (shots)   15/1  M410' on one line
                nm = [t for t in words if abs(t[1] - p[1]) < 3 and t[2] <= p[0] + 1 and p[0] - t[2] < 260
                      and not re.fullmatch(r"[A-Z]\.", t[4])]
                tiles.append([p, right[0], nm, "list"]); used.update(id(t) for t in nm + [p, right[0]]); continue
            below = [t for t in words if 4 < t[1] - p[1] < 16 and abs(cx(t) - cx(p)) < 30 and ITEM.match(t[4])]
            item = min(below, key=lambda t: abs(cx(t) - cx(p)), default=None)
            tiles.append([p, item, [], "tile"]); used.add(id(p))
            if item: used.add(id(item))
        for t in words:                     # name lines: above the packing line, nearest tile column
            if id(t) in used or t[0] > 540 or t[2] < 60 or t[1] < 40: continue
            cands = [tl for tl in tiles if tl[3] == "tile" and 0 < tl[0][1] - t[1] <= 40 and abs(cx(t) - cx(tl[0])) < 75]
            if cands:
                min(cands, key=lambda tl: (abs(cx(t) - cx(tl[0])), tl[0][1] - t[1]))[2].append(t)
        for p, item, nm, kind in tiles:
            name = clean(" ".join(x[4] for y, l in d.lines_of(nm) for x in l))
            if not name: continue
            sku = item[4] if item else ""
            key = (sku, name, p[4])
            if key in seen: continue
            seen.add(key)
            shots = ""
            m = re.search(r"\((\d+)\)\s*$", name)
            if m: shots, name = m.group(1), name[:m.start()].strip()
            shots = shots or shots_of(name)
            b, code = brand_of(sku, LEGEND_2026) if sku else ("", "")
            extra = {"brand_code": code} if code else {}
            rows.append(d.row(store, URL26, name=name, brand=b, sku=sku, category=title, shots=shots, pack=p[4],
                              case_price="", unit_price="", price="",
                              price_note="no price in the Schneitter 2026 1.4G catalog", **extra))
    d.write("schneitter-2026-catalog", rows)


# ------------------------------------------------------------------ 3. 2026 pro-line list
def read_2026_pro():
    store = "schneitter-2026-pro-line-list"
    text = d.pdftext(d.download(URL26P, "schneitter-2026-pro.pdf"))
    item_line = re.compile(r"^\s{0,12}(" + ITEM_RE + r")\s+(\S.*?)(?:\s{2,}(" + PACK_RE + r"))?\s*$")
    rows, cat, brand, pending = [], "", "", []
    for ln in text.split("\n"):
        s = ln.strip()
        if not s: continue
        if re.search(r"DISCOUNT - FULL CASES|FIREWORKS BRANDS LEGEND", s): break
        if s.startswith("QTY."):
            cat = re.sub(r"(?i)\s*,?\s*CONT'?D\.?", "", re.split(r"\s{2,}", s)[1] if len(re.split(r"\s{2,}", s)) > 1 else "")
            cat = re.sub(r"(?i)^ITEM NO\.\s*", "", cat).strip()
            for k, b in PRO_BRANDS:
                if k in cat: brand = b
            pending = []; continue
        if re.fullmatch(r"Page \d+", s): pending = []; continue
        m = item_line.match(ln)
        if m and re.search("[A-Z]", m.group(1)) and not re.fullmatch(r"[A-Z]+", m.group(1)):
            item, rest, pack = m.groups()
            name = clean(" ".join(pending + [rest])); pending = []
            b = brand
            shots = shots_of(name)
            rows.append(d.row(store, URL26P, name=name, brand=b, sku=item, category=cat.title(), shots=shots,
                              pack=pack or "", case_price="", unit_price="", price="", fireworks_class="pro-line",
                              price_note="no price printed in the Schneitter 2026 pro-line list (price column empty)"))
            continue
        if len(ln) - len(ln.lstrip()) >= 15:
            if not re.search(r"[a-z]", s):          # section heading: 'WIZARD SLICE CAKES', 'T-SKY FIREWORKS PRO'
                if s in ("ONLY",) or s.startswith("PRO LINE"): continue
                for k, b in PRO_BRANDS:
                    if k in s: brand = b
                cat = s
                pending = []; continue
            pending.append(s)
    d.write("schneitter-2026-pro", rows)


read_2024()
read_2026_catalog()
read_2026_pro()
