"""dominatorfireworks.com (Dominator Fireworks, maker) - static HTML catalogue + the maker's current item list (xlsx).

Sources (both linked from the site's own pages):
  1. https://dominatorfireworks.com/assets/files/DM-List-7-23-25.xlsx  (linked on the home page): the current line,
     one row per item: Item #, Brand, Category, Name, PKG, Notes, Performance Description, Youtube Video,
     Physical Photo Link (.jpg) and Physical Video Link (.mp4 on dominatorfireworks.com/video/).
  2. The HTML catalogue: products.html -> category pages (200G.html, 500G.html, ...) -> detail pages
     /<category>/<ITEM>-<Name>.html with "Item #:", "Packing:", description, image and a YouTube iframe.
Rows are merged by item number (xlsx first; catalogue-only items, mostly older ones, are added after).
www.dominatorfireworks.com is the same site (pages link both hosts); everything is written to this one file.
No prices or barcodes are shown.  Usage: python3 sites/dominatorfireworks.com.py [--no-head]
"""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import collections, html, io, json, re, sys, urllib.parse, urllib.request
sys.path.insert(0, _DRIVE_BUILDER)
sys.path.insert(0, _HERE_PARENT)
from pf_builder.sources import PoliteFetcher, Blocked, USER_AGENT, youtube_ids, canonical_brand, normalize_gtin
from crawl import text, shots_of, duration_of, codes_in

W = _WORK
DOMAIN = "dominatorfireworks.com"
BASE = "https://" + DOMAIN
XLSX = BASE + "/assets/files/DM-List-7-23-25.xlsx"
OUT = f"{W}/out/{DOMAIN}.jsonl"
HEADCACHE = f"{W}/cache/dominator_head.json"
fetch = PoliteFetcher(delay=1.2, timeout=60, cache_dir=W + "/cache")
log = lambda *a: print(*a, flush=True)
CHROME_IMG = re.compile(r"(?i)fireworks_top|cat_menu|zoom\.png|apa\.jpg|nfalogo|pgi\.jpg|logo|button|banner|\.gif$")


def key(item):
    return re.sub(r"[^A-Z0-9]", "", (item or "").upper())


def binary(url):
    """A binary file (the xlsx) through the same polite fetcher: robots check, honest UA, per-host delay."""
    if not fetch.allowed(url):
        raise RuntimeError("robots disallows " + url)
    fetch._wait(urllib.parse.urlsplit(url).netloc)
    status, data = fetch.opener(url)
    if status in (401, 403, 429):
        raise Blocked(f"{status} for {url}")
    if status >= 400:
        raise RuntimeError(f"{status} for {url}")
    return data


try: _heads = json.load(open(HEADCACHE))
except Exception: _heads = {}
def exists(url):
    """HEAD request (no download) to confirm a listed photo/video file is really there."""
    if url in _heads: return _heads[url]
    ok = False
    if fetch.allowed(url):
        fetch._wait(urllib.parse.urlsplit(url).netloc)
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, method="HEAD", headers={"User-Agent": USER_AGENT}), timeout=30)
            ok = r.status == 200 and not (r.headers.get("Content-Type") or "").startswith("text/")
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 429): raise Blocked(f"{e.code} for {url}")
        except Exception:
            pass
    _heads[url] = ok
    json.dump(_heads, open(HEADCACHE, "w"))
    return ok


def xlsx_rows():
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(binary(XLSX)), read_only=True, data_only=True)
    ws = wb.worksheets[0]
    it = ws.iter_rows(values_only=True)
    head = [str(h or "").strip().lower() for h in next(it)]
    col = lambda name: next(i for i, h in enumerate(head) if h.startswith(name))
    out = []
    for r in it:
        g = lambda name: str(r[col(name)] or "").strip()
        if not g("item"): continue
        out.append(dict(item=g("item"), brand=g("brand"), category=g("product category"), name=g("product name"),
                        pkg=g("pkg"), notes=g("notes"), desc=g("performance"), youtube=g("youtube"),
                        photo=g("physical photo"), mp4=g("physical video")))
    return out


def norm(url):
    p = urllib.parse.urlsplit(url)
    return urllib.parse.urlunsplit(("http", DOMAIN, urllib.parse.quote(p.path.strip()), "", ""))


def catalogue_pages():
    home = fetch(BASE + "/products.html")
    cats = []
    for h in re.findall(r'href="([^"#?]+\.html)"', home):
        u = urllib.parse.urljoin(BASE + "/products.html", h)
        if urllib.parse.urlsplit(u).netloc.replace("www.", "") == DOMAIN and u.count("/") == 3:
            name = u.rsplit("/", 1)[1]
            if re.match(r"(?i)(200G|500G|artillery|assortments|bottle_rockets|candles|crackers|fountains|generics|missiles|new|"
                        r"novelty|parachutes|rockets|sparklers|tubes|wheels|winged|supplies|promo|NCFS)\.html$", name):
                cats.append(norm(u))
    details = {}
    for c in dict.fromkeys(cats):
        try:
            pg = fetch(c) if fetch.allowed(c) else ""
        except Blocked: raise
        except Exception as e: log("  cat", c, e); continue
        for h in re.findall(r'href="([^"#?]+\.html)"', pg):
            u = urllib.parse.urljoin(c, h)
            path = urllib.parse.urlsplit(u).path
            if urllib.parse.urlsplit(u).netloc.replace("www.", "") == DOMAIN and path.count("/") == 2 and \
                    re.search(r"(?i)/dm|/d-|/dusa", path):
                details.setdefault(norm(u).lower(), (norm(u), c.rsplit("/", 1)[1][:-5]))
    log(f"{len(cats)} category pages, {len(details)} detail pages")
    return list(details.values())


CAT_NAMES = {"200G": "200G Cakes", "500G": "500G Cakes", "artillery": "Artillery", "assortments": "Assortments",
             "bottle_rockets": "Bottle Rockets", "candles": "Roman Candles", "crackers": "Firecrackers",
             "fountains": "Fountains", "generics": "Generics", "missiles": "Missiles", "novelty": "Novelties",
             "parachutes": "Parachutes", "rockets": "Rockets", "sparklers": "Sparklers", "tubes": "Single Shot Tubes",
             "wheels": "Wheels", "winged": "Winged", "supplies": "Supplies", "promo": "Promo"}


def parse_detail(url, catslug):
    pg = fetch(url)
    body = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", pg)
    t = text(body)
    m = re.search(r"Item #\s*:?\s*((?:D|DM|DUSA|DMP)[A-Z0-9\-]*\d[A-Z0-9\-]*)", t, re.I)
    if not m: return None
    item = m.group(1).upper().rstrip("-")
    pack = re.search(r"Packing:\s*([\d\s/]+)", t)
    pack = re.sub(r"\s+", "", pack.group(1)) if pack else ""
    ups = []
    for c in re.findall(r"(?i)UPC\s*:?\s*(\d[\d \-]{10,16}\d)", t):
        c = normalize_gtin(re.sub(r"\D", "", c))
        if c and c not in ups: ups.append(c)
    crumb = re.search(r"Catalog\s*:\s*([^:]+?)\s*:\s*", t)
    seg = t[crumb.end():m.start()] if crumb else ""
    name = ""
    tm = re.search(r"Item #\s*:?\s*" + re.escape(m.group(1)) + r"\s*(.*?)\s*(?:Packing|CBM|Item Size)", t, re.I)
    if tm and 1 < len(tm.group(1)) < 70: name = tm.group(1).strip(" -")
    slug = urllib.parse.urlsplit(url).path.rsplit("/", 1)[1][:-5]
    rest = re.sub(r"(?i)^" + re.escape(item).replace("\\-", "[-_]?") + r"[-_]?", "", slug)
    if not name and re.search(r"[-_]", rest):
        name = re.sub(r"[-_]+", " ", rest).strip()
    if not name:  # the breadcrumb's last part, e.g. "Dominator First Strike"
        mm = re.match(r"\s*(?:Dominator\s+)?(.{2,40}?)\s{2,}", seg)
        name = mm.group(1) if mm else re.sub(r"[-_]+", " ", rest)
    # description: the breadcrumb tail minus the leading item # / name heading
    desc = seg
    for lead in (r"Dominator\s+", re.escape(item) + r"\s*", re.escape(name) + r"\s*", r"Dominator\s+" + re.escape(name) + r"\s*"):
        desc = re.sub(r"(?i)^\s*" + lead, "", desc)
    name = re.sub(r"(?i)^(?:D[MP]?|DUSA)[\s\-]?[A-Z]?\d[\w\-]*\s+", "", name.strip())
    name = re.sub(r"(?i)^Dominator\s+(?=\S)", "", name) if len(name) > 14 else name
    for lead in (r"(?:D[MP]?|DUSA)[\s\-]?[A-Z]?\d[\w\-]*\s+", r"Dominator\s+", re.escape(name) + r"\s*"):
        desc = re.sub(r"(?i)^\s*" + lead, "", desc)
    desc = re.sub(r"\s+", " ", desc).strip()
    desc = re.sub(r"\s+([!.,])", r"\1", desc)
    category = CAT_NAMES.get(catslug) or (crumb.group(1).strip() if crumb else "")
    yt = youtube_ids(pg)
    img = ""
    for src in re.findall(r'<img[^>]+\ssrc="([^"]+)"', pg):
        if not CHROME_IMG.search(src) and not re.search(r"(?i)ncfs|video\.png|progresspyro", src):
            img = urllib.parse.urljoin(url, src.strip()); break
    return dict(item=item, name=name, pack=pack, category=category, desc=desc, yt=yt, img=img, upcs=ups)


def main(check_files=True):
    rows, by_key = [], {}
    for x in xlsx_rows():
        vid = ""
        yt = youtube_ids(x["youtube"])
        if yt:
            vid = f"https://www.youtube.com/watch?v={yt[0]}"
        elif x["mp4"] and (not check_files or exists(x["mp4"])):
            vid = x["mp4"]
        img = x["photo"] if x["photo"] and (not check_files or exists(x["photo"])) else ""
        desc = " ".join(s for s in (x["desc"], x["notes"]) if s)
        r = dict(store=DOMAIN, url=f"{XLSX}#{x['item']}", name=x["name"], brand=canonical_brand("Dominator"), sku=x["item"],
                 upcs=[], price="", compare_at="", currency="USD", category=x["category"],
                 shots=shots_of(x["name"], x["desc"]), duration=duration_of(x["desc"]), description=desc[:600],
                 video=vid, image=img, case_pack=x["pkg"].strip("[]"), line=x["brand"], source="DM-List xlsx")
        rows.append(r); by_key[key(x["item"])] = r
        if len(rows) % 100 == 0: log(f"  xlsx {len(rows)}")
    log(f"xlsx: {len(rows)} items")
    added = enriched = 0
    for url, slug in catalogue_pages():
        if not fetch.allowed(url): continue
        try: d = parse_detail(url, slug)
        except Blocked: raise
        except Exception as e: log("  detail", url, e); continue
        if not d or not d["item"]: continue
        vid = f"https://www.youtube.com/watch?v={d['yt'][0]}" if len(d["yt"]) == 1 else ""
        r = by_key.get(key(d["item"]))
        if r:  # current item: point at its catalogue page and fill gaps
            if r["url"].startswith(XLSX): r["url"] = url
            if not r["video"]: r["video"] = vid
            if not r["image"]: r["image"] = d["img"]
            if len(r["description"]) < 40 and d["desc"]: r["description"] = (d["desc"] + " " + r["description"]).strip()[:600]
            if not r["shots"]: r["shots"] = shots_of(d["name"], d["desc"])
            r["upcs"] += [c for c in d["upcs"] if c not in r["upcs"]]
            enriched += 1
            continue
        r = dict(store=DOMAIN, url=url, name=d["name"], brand=canonical_brand("Dominator"), sku=d["item"], upcs=d["upcs"],
                 price="", compare_at="", currency="USD", category=d["category"], shots=shots_of(d["name"], d["desc"]),
                 duration=duration_of(d["desc"]), description=d["desc"][:600], video=vid, image=d["img"],
                 case_pack=d["pack"], line="", source="catalogue page (not in current xlsx list)")
        rows.append(r); by_key[key(d["item"])] = r; added += 1
    log(f"catalogue: {enriched} matched xlsx items, {added} catalogue-only items")
    n = collections.Counter(r["video"] for r in rows if r["video"])
    for r in rows:
        if r["video"] and n[r["video"]] > 2: r["video"] = ""
    with open(OUT, "w") as f:
        for r in rows: f.write(json.dumps(r) + "\n")
    log(f"DONE {DOMAIN}: {len(rows)} rows")


if __name__ == "__main__":
    main(check_files="--no-head" not in sys.argv)
