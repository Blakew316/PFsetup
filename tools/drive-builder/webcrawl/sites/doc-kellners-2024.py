"""Kellner's Fireworks (kellfire.com, Wesley PA) 2024 consumer 1.4G catalog ('2024 CONSUMER 1.4G FIREWORKS
WHOLESALE PRICING INFORMATION'), same layout as the 2026 list, read the same way as doc-kellners-2026.py: item #, name (+ '(N Shots-M Seconds)'), description, case pack, CASE price and
package price, FOB Wesley PA. Read from word boxes: each price row is paired, in page order, with the item number
in the left column (item numbers can sit above, beside or far above the price line, e.g. assortments); every other
word goes to the nearest row and to a column by the x of the page's own header. Kellner's plain 4-digit numbers are
its own (dealer_item); in the 2024 layout a prefix often sits on the line above the number and is joined back.
Prefixed codes (PTF ####, JT####, MFR ...) look like factory codes and also go in sku."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, re; sys.path.insert(0, __import__("os").path.dirname(__file__))
import _docfetch as d
URL = "https://www.kellfire.com/sites/default/files/2024-02/2024consumerfireworkcatalog_web_0.pdf"
STORE = "kellfire.com-2024-consumer-catalog"
pages = d.bbox_pages(d.download(URL, "kellfire-2024.pdf"))
ITEM = re.compile(r"^(?:\d{4}[A-Z]{0,2}|[A-Z]{2,3} ?\d[\d.]*[A-Z]?)$")
PRICE = re.compile(r"^\$?[\d,]*\d\.\d\d$|^N/A$|^\$$")
SHOTS = re.compile(r"\(\s*(?:(\d+)\s*Shots?\s*)?[-–]?\s*(?:(\d+)(?:\s*to\s*\d+)?\s*Seconds)?\s*\)", re.I)
rows = []
hdr = None
cat = ""
def merge_prefix(words):
    """2024 layout: factory-code prefixes (PTF, MFR, JT) sit on their own line above the number ('PTF' / '4211',
    'MFR' / '1.75'); join them into one item word on the number's line."""
    words = list(words)
    for w in [w for w in words if w[0] < 70 and re.fullmatch(r"PTF|MFR|JT", w[4])]:
        nxt = [v for v in words if v[0] < 70 and 0 < v[1] - w[1] < 32 and re.fullmatch(r"\d[\d.]*[A-Z]{0,2}", v[4])]
        if not nxt or any(v[0] < 70 and v[1] == w[1] and v is not w for v in words): continue
        v = min(nxt, key=lambda v: v[1])
        words[words.index(v)] = (v[0], v[1], v[2], v[3], w[4] + " " + v[4]); words.remove(w)
    return words


for width, words in pages:
    words = merge_prefix(words)
    lines = d.lines_of(words)
    hl = next((l for y, l in lines if [w[4] for w in l][:2] in (["ITEM", "#"], ["ITEM", "NO."])), None)
    if hl is None:                                 # continuation page without a header: previous page's columns
        if hdr is None: continue
        hl, xs, pkg = hdr; hy = -1e9
    else:
        hy = hl[0][1]
        xs = {}
        for w in hl:
            if w[4] in ("CASE",): xs.setdefault("pack" if "pack" not in xs else "case", w[0])
            else: xs.setdefault(w[4], w[0])
        pkg = next((w[0] for w in words if w[4] == "PKG" and abs(w[1] - hy) < 14), xs.get("case", 0) + 70)
        hdr = (hl, xs, pkg)
    xn, xd, xp, xc = xs["NAME"], xs["DESCRIPTION"], xs["pack"], xs["case"]
    body = [(y, l) for y, l in lines if y > hy + 6 and not (len(l) == 1 and re.fullmatch(r"\d{1,3}|PRICE", l[0][4]))]
    items, prices, cats, rest = [], [], [], []
    for y, l in body:
        txt = [w[4] for w in l]
        first = l[0]
        k = 0
        if first[0] < xn - 12:
            if ITEM.match(txt[0]): k = 1
            elif len(txt) > 1 and l[1][0] < xn - 12 and ITEM.match(txt[0] + " " + txt[1]): k = 2
        if k:
            items.append((y, " ".join(txt[:k]))); l = l[k:]
        elif first[0] < hl[0][0] + 15 and not any(PRICE.match(t) for t in txt) and \
                re.sub(r"(?i)\s*continued", "", " ".join(txt)).upper() == re.sub(r"(?i)\s*continued", "", " ".join(txt)):
            c = " ".join(w[4] for w in l if w[0] < xc - 40 and "FOB" not in w[4].upper())
            cats.append((y, re.sub(r"(?i)\s*continued$", "", c).strip())); continue
        pr = [w for w in l if w[0] >= xc - 40 and PRICE.match(w[4])]
        if pr:
            prices.append((y, pr)); l = [w for w in l if w not in pr]
        rest.extend(w for w in l)
    if len(items) != len(prices):
        print("page mismatch", round(hy), len(items), len(prices), [i[1] for i in items], file=sys.stderr)
        continue
    page_rows = []
    for (iy, item), (py, pr) in zip(items, prices):
        page_rows.append({"lo": min(iy, py), "hi": max(iy, py), "item": item, "pr": pr, "words": [],
                          "cat": next((c for cy, c in reversed(cats) if cy < min(iy, py)), None)})
    # clusters of text lines with no blank line between them; a cluster belongs to the row whose span it
    # overlaps (word by word to the nearest when it overlaps several), else to the nearest row
    clusters = []
    for y, l in d.lines_of(rest):
        if clusters and y - clusters[-1][1] < 11: clusters[-1][1] = y; clusters[-1][2].extend(l)
        else: clusters.append([y, y, list(l)])
    blocked = lambda y, r: any(min(y, r["lo"]) < cy < max(y, r["hi"]) for cy, _ in cats)   # never across a category
    dist = lambda r, y: 0 if r["lo"] - 2 <= y <= r["hi"] + 2 else min(abs(y - r["lo"]), abs(y - r["hi"]))
    loose = []
    for y0, y1, ws in clusters:
        over = [r for r in page_rows if r["lo"] - 2 <= y1 and y0 <= r["hi"] + 2]
        if not over: loose.append((y0, y1, ws)); continue
        for w in ws:
            r = min(over, key=lambda r: dist(r, w[1]))
            r["words"].append(w)
    for r in page_rows:                            # extent of each row after the overlapping clusters
        ys = [w[1] for w in r["words"]] + [r["lo"], r["hi"]]
        r["top"], r["bot"] = min(ys), max(ys)
    for y0, y1, ws in loose:
        below = [r for r in page_rows if r["lo"] > y1 and r["top"] - y1 <= 100 and not blocked(y1, r)]
        if below and all(w[0] < xd - 6 for w in ws):
            r = below[0]                           # a name block standing alone goes to the row under it
        else:
            gap = lambda r: max(r["top"] - y1, y0 - r["bot"], 0)
            cand = [r for r in page_rows if not blocked(y0, r)]
            if not cand: continue
            r = min(cand, key=gap)
            if gap(r) > (130 if r["lo"] > y1 else 60): continue   # 2024: tall assortment blocks start far above the price row
        r["words"].extend(ws); r["top"], r["bot"] = min(r["top"], y0), max(r["bot"], y1)
    for r in page_rows:
        if r["cat"] is not None: cat = r["cat"]
        ws = sorted(r["words"], key=lambda w: (round(w[1]), w[0]))
        col = lambda lo, hi: " ".join(w[4] for w in d.lines_of([w for w in ws if lo <= w[0] < hi]) for w in w[1])
        name = col(-1, xd - 6)
        desc = col(xd - 6, xp - 6)
        pack_txt = col(xp - 6, min([w[0] for w in r["pr"]] + [xc]) - 2)
        caseprice = unit = ""
        toks = [w for w in r["pr"] if w[4] != "$"]
        for w in toks:
            v = w[4].replace("$", "").replace(",", "")
            if abs(w[2] - (xc + 40)) <= abs(w[2] - (pkg + 30)) and not caseprice: caseprice = v
            else: unit = v
        caseprice = "" if caseprice == "N/A" else caseprice
        unit = "" if unit == "N/A" else unit
        shots = dur = ""
        m = SHOTS.search(name)
        if m and (m.group(1) or m.group(2)):
            shots, dur = m.group(1) or "", (m.group(2) + " s") if m.group(2) else ""
            name = (name[:m.start()] + name[m.end():]).strip()
        m = re.search(r"\(\s*(\d+)\s*seconds?\s+duration\s*\)", name, re.I)     # '(40 second duration)'
        if m:
            dur = dur or m.group(1) + " s"; name = (name[:m.start()] + name[m.end():]).strip()
        if not shots:
            s = re.search(r"(\d+)\s*SHOTS?\b", name + " " + desc, re.I)
            shots = s.group(1) if s else ""
        nums = [n.replace(",", "") for n in re.findall(r"\d[\d,]*", pack_txt)]
        if not nums: pack = "1/1" if pack_txt.lower() == "each" else ""
        elif not pack_txt[:1].isdigit(): pack = "/".join(["1"] + nums)        # 'Box of 25 Pieces'
        elif len(nums) == 1: pack = nums[0] + "/1"                           # '48 Pieces'
        else: pack = "/".join(nums)                                          # '24 Packs of 6 Roman Candles'
        item = r["item"]
        maker = item if re.match(r"(?:PTF|JT) ?\d", item) else ""      # factory codes; MFR racks are Kellner's own
        brand = "J-Tek" if "J-Tek Brand" in desc else ""
        rows.append(d.row(STORE, URL, name=re.sub(r"\s+", " ", name).strip(), brand=brand, sku=maker, dealer_item=item,
                          category=(r["cat"] or cat).title(), description=desc[:600], shots=shots, duration=dur,
                          case_price=caseprice, unit_price=unit, pack=pack, pack_text=pack_txt,
                          price=caseprice or unit,
                          price_note=("Kellner's 2024 consumer catalog (FOB Wesley PA): price = price per case"
                                      if caseprice else "Kellner's 2024 consumer catalog (FOB Wesley PA): price = package price (no case price listed)")
                                     + "; unit_price = package (PKG) price; volume discounts not applied"))
d.write("kellners-2024", rows)
