"""Polite binary download for public catalogue documents (BRIEF2): honest UA, robots.txt, >=1.2 s per host,
stop on 401/403/429. Files land in <work>/docs/<name>."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import sys, time, urllib.request, urllib.error, urllib.parse, json, re, subprocess, hashlib
from pathlib import Path
sys.path.insert(0, _DRIVE_BUILDER)
from pf_builder.sources import PoliteFetcher, Blocked, normalize_gtin, USER_AGENT  # noqa
WORK = Path(__file__).resolve().parent.parent
DOCS = WORK / "docs"; DOCS.mkdir(exist_ok=True)
FETCH = PoliteFetcher(delay=1.2, timeout=60, cache_dir=str(WORK / "cache"))
_last = {}

def download(url, name=None):
    if not FETCH.allowed(url):
        raise Blocked(f"robots.txt disallows {url}")
    name = name or hashlib.sha1(url.encode()).hexdigest()[:16]
    path = DOCS / name
    if path.exists() and path.stat().st_size > 0:
        return path
    host = urllib.parse.urlsplit(url).netloc
    gap = 1.2 - (time.monotonic() - _last.get(host, -99))
    if gap > 0: time.sleep(gap)
    _last[host] = time.monotonic()
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            data = r.read()
    except urllib.error.HTTPError as e:
        if e.code in (401, 403, 429):
            raise Blocked(f"{host} answered {e.code} for {url}")
        raise
    path.write_bytes(data)
    return path

def pdftext(path, layout=True):
    args = ["pdftotext"] + (["-layout"] if layout else []) + [str(path), "-"]
    return subprocess.run(args, capture_output=True, text=True).stdout

def row(store, url, **kw):
    r = {"store": store, "url": url, "name": "", "brand": "", "sku": "", "upcs": [], "price": "", "compare_at": "",
         "currency": "USD", "category": "", "shots": "", "duration": "", "description": "", "video": "", "image": ""}
    r.update(kw)
    return r

def write(short, rows):
    out = WORK / "out" / f"doc-{short}.jsonl"
    with open(out, "w") as f:
        for r in rows: f.write(json.dumps(r) + "\n")
    print(f"doc-{short}: {len(rows)} rows, upc {sum(1 for r in rows if r['upcs'])}, sku {sum(1 for r in rows if r['sku'])}, price {sum(1 for r in rows if r['price'])}")
    return out

UPC_RE = re.compile(r"(?<!\d)(\d[\d \-]{10,16}\d)(?!\d)")
def upcs_in(text):
    out = []
    for m in UPC_RE.finditer(text):
        g = normalize_gtin(m.group(1))
        if g and g not in out: out.append(g)
    return out

SEG_RE = re.compile(r"\S(?:.*?\S)?(?=\s{3,}|\s*$)")
def column_blocks(page_text, item_re):
    """Multi-column catalogue page -> list of (match, [text lines of that item's block]).
    item_re must have groups (sku, name). Text after an item heading is given to the item whose
    column starts nearest to the left of the text segment, until the next row of headings."""
    lines = page_text.split("\n")
    out, cur = [], []
    for ln in lines:
        ms = list(item_re.finditer(ln))
        if ms:
            cur = []
            for m in ms:
                ent = [m, []]
                out.append(ent); cur.append((m.start(), ent))
            # text in the same line between headings is not expected; skip
            continue
        if not cur: continue
        for s in SEG_RE.finditer(ln):
            x = s.start()
            best = None
            for start, ent in cur:
                if start - 12 <= x: best = ent
            if best is None: best = cur[0][1]
            best[1].append(s.group(0))
    return out

def bbox_pages(path):
    """pdftotext -bbox -> list of pages, each a list of (x0, y0, x1, y1, word), plus page width."""
    import html as _h
    xml = subprocess.run(["pdftotext", "-bbox", str(path), "-"], capture_output=True, text=True).stdout
    pages = []
    for pm in re.finditer(r'<page width="([\d.]+)" height="([\d.]+)">(.*?)</page>', xml, re.S):
        words = [(float(a), float(b), float(c), float(e), _h.unescape(w)) for a, b, c, e, w in
                 re.findall(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>', pm.group(3))]
        pages.append((float(pm.group(1)), words))
    return pages

def lines_of(words, ytol=3):
    """Group words into lines (sorted by y then x)."""
    ws = sorted(words, key=lambda w: (round(w[1]), w[0]))
    lines = []
    for w in ws:
        if lines and abs(lines[-1][0] - w[1]) <= ytol:
            lines[-1][1].append(w)
        else:
            lines.append([w[1], [w]])
    return [(y, sorted(l, key=lambda w: w[0])) for y, l in lines]

def geo_blocks(page, is_head, margin=8):
    """Headings = words for which is_head(word) is true. Each heading owns words to its right/below,
    inside its column (up to the next heading to the right on the same row) and above the next heading
    below in that column. Returns [(heading_word, [lines of words])]."""
    width, words = page
    heads = [w for w in words if is_head(w[4])]
    out = []
    for h in heads:
        same_row = sorted([g for g in heads if abs(g[1] - h[1]) < 6], key=lambda g: g[0])
        i = same_row.index(h)
        x_lo = h[0] - margin if i == 0 else h[0] - margin
        x_hi = same_row[i + 1][0] - margin if i + 1 < len(same_row) else width
        if i == 0 and False: pass
        below = [g[1] for g in heads if g[1] > h[1] + 6 and g[0] < x_hi and g[2] > x_lo]
        y_hi = min(below) - 2 if below else 1e9
        mine = [w for w in words if x_lo <= w[0] < x_hi and h[1] - 2 <= w[1] < y_hi]
        out.append((h, lines_of(mine)))
    return out

def anchor_blocks(lines, is_anchor, stop=lambda l: False, reach=4):
    """Rows whose fields wrap above and below one 'anchor' line (e.g. the line with the price).
    Every other line within `reach` lines goes to the nearest anchor (ties go to the earlier one);
    lines for which stop() is true (headers, section titles, page footers) belong to nobody.
    Returns [(anchor_index, [line indexes in order])]."""
    anchors = [i for i, l in enumerate(lines) if is_anchor(l)]
    owned = {a: [a] for a in anchors}
    import bisect
    for i, l in enumerate(lines):
        if i in owned or not l.strip() or stop(l): continue
        k = bisect.bisect_left(anchors, i)
        cands = [a for a in anchors[max(0, k - 1):k + 1] if abs(a - i) <= reach]
        # don't reach across a stop line
        cands = [a for a in cands if not any(stop(lines[j]) for j in range(min(a, i) + 1, max(a, i)))]
        if not cands: continue
        a = min(cands, key=lambda a: (abs(a - i), a))
        owned[a].append(i)
    return [(a, sorted(v)) for a, v in owned.items()]

def col_text(lines, idxs, lo, hi, gap=2):
    """Join the text segments that start in columns [lo, hi) on the given lines."""
    pat = re.compile(r"\S(?:.*?\S)?(?=\s{%d,}|\s*$)" % gap)
    out = []
    for i in idxs:
        for m in pat.finditer(lines[i]):
            if lo <= m.start() < hi: out.append(m.group(0))
    return " ".join(out)
