"""TNT Fireworks catalogue -> out/www.tntfireworks.com.jsonl

TNT product pages (/fireworks/cat/<category>/<pid>-<slug>) show a labelled attribute list
(Product Description, Number of Shots, Item Category, UPC), an optional per-product demo
embed in <div id='video'> (Vimeo / YouTube), and preview MP4s (s1.tntfireworks.com/d/products/<pid>/preview-*.mp4)
for carousel products; preview clips are matched to their own product id after the crawl.
No prices are shown (stand / supercenter pricing varies), and no maker item numbers.
Usage: python3 sites/www.tntfireworks.com.py
"""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import html, json, re, sys
WORK = _WORK
sys.path.insert(0, _DRIVE_BUILDER); sys.path.insert(0, WORK)
from pf_builder.sources import PoliteFetcher, Blocked, normalize_gtin, youtube_ids, tnt_videos
from crawl import text, shots_of, duration_of

DOMAIN = "www.tntfireworks.com"
BASE = "https://" + DOMAIN
SKIP_CATS = {"apparel", "other-merch", "firing-systems"}


def log(m): print(m, flush=True)


def lines_of(page):
    t = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", page)
    t = html.unescape(re.sub(r"<[^>]+>", "\n", t))
    return [l.strip() for l in t.splitlines() if l.strip()]


def after(lines, label):
    for i, line in enumerate(lines):
        m = re.match(rf"^{label}\s*:?\s*(.*)$", line, re.I)
        if m:
            return m.group(1).strip() or (lines[i + 1] if i + 1 < len(lines) else "")
    return ""


def product_urls(fetch):
    robots = fetch(BASE + "/robots.txt")
    todo = re.findall(r"(?im)^sitemap:\s*(\S+)", robots) or [BASE + "/sitemap.xml"]
    urls, seen = [], set()
    while todo:
        sm = todo.pop()
        if sm in seen: continue
        seen.add(sm)
        for loc in re.findall(r"<loc>\s*([^<]+?)\s*</loc>", fetch(sm)):
            loc = html.unescape(loc)
            if re.search(r"\.xml(\.gz)?$", loc): todo.append(loc)
            elif re.search(r"/fireworks/cat/[^/]+/\d+", loc): urls.append(loc)
    return sorted(set(urls))


def parse(url, page):
    L = lines_of(page)
    og = re.search(r'og:title"\s+content="([^"]*)"', page)
    name = html.unescape(og.group(1)).strip() if og else ""
    name = re.sub(r"^.*\|\s*", "", name) or (L[0] if L else "")
    m = re.search(r"/fireworks/cat/([^/]+)/(\d+)", url)
    cat_slug, pid = m.group(1), m.group(2)
    raw_upc = re.sub(r"\D", "", after(L, "UPC"))
    if len(raw_upc) == 11: raw_upc = "0" + raw_upc  # the site drops UPC-A's leading zero
    upc = normalize_gtin(raw_upc)
    desc = after(L, "Product Description")
    shots_txt = after(L, "Number of Shots") or after(L, "Shot Count")
    cat = after(L, "Item Category") or cat_slug.replace("-", " ").title()
    dims = after(L, r"Dimensions \(Inches\)")
    vid = ""
    vb = re.search(r"(?is)id='video'.*?</div>", page) or re.search(r'(?is)id="video".*?</div>', page)
    if vb:
        mv = re.search(r"player\.vimeo\.com/video/(\d+)", vb.group(0))
        yt = youtube_ids(vb.group(0))
        vid = f"https://vimeo.com/{mv.group(1)}" if mv else (f"https://www.youtube.com/watch?v={yt[0]}" if yt else "")
    img = re.search(r'og:image"\s+content="([^"]+)"', page)
    return dict(store=DOMAIN, url=url, name=name, brand="TNT Fireworks", sku="", upcs=[upc] if upc else [],
                price="", compare_at="", currency="USD", category=cat,
                shots=(re.search(r"\d+", shots_txt).group() if re.search(r"\d+", shots_txt) else shots_of(name)),
                duration=duration_of(desc), description=desc[:600], video=vid,
                image=img.group(1) if img else "", dimensions=dims, pid=pid, _cat=cat_slug)


def main():
    fetch = PoliteFetcher(delay=1.2, timeout=30, cache_dir=WORK + "/cache")
    urls = product_urls(fetch)
    log(f"{len(urls)} product pages")
    rows, previews = [], {}
    # Category listings carry preview clips (data-video-preview-src) for many more products than product pages do.
    for cat in sorted({re.search(r"/fireworks/cat/([^/]+)/", u).group(1) for u in urls} - SKIP_CATS):
        n, last = 1, 1
        while n <= last:
            lu = f"{BASE}/fireworks/cat/{cat}" + (f"?page={n}&query=" if n > 1 else "")
            n += 1
            if not fetch.allowed(lu): continue
            try: lp = fetch(lu)
            except Blocked: raise
            except Exception as e: log(f"  {lu}: {e}"); continue
            last = max([last] + [int(x) for x in re.findall(r"[?&]page=(\d+)", lp)])
            for k, v in tnt_videos(lp).items(): previews.setdefault(k, v)
            for h in re.findall(r'href="(/fireworks/cat/[^/"]+/\d+-[^"?#]+)"', lp):
                if BASE + h not in urls: urls.append(BASE + h)
    log(f"{len(previews)} preview clips from listings; {len(urls)} product pages")
    for i, u in enumerate(urls, 1):
        if not fetch.allowed(u): continue
        try: page = fetch(u)
        except Blocked: raise
        except Exception as e: log(f"  {u}: {e}"); continue
        for k, v in tnt_videos(page).items(): previews.setdefault(k, v)
        r = parse(u, page)
        if r["_cat"] not in SKIP_CATS and r["name"]: rows.append(r)
        if i % 100 == 0: log(f"  {i}/{len(urls)}")
    with open(f"{WORK}/out/{DOMAIN}.jsonl", "w") as f:
        for r in rows:
            if not r["video"] and r["pid"] in previews: r["video"] = previews[r["pid"]]
            r.pop("_cat")
            f.write(json.dumps(r) + "\n")
    log(f"DONE {DOMAIN}: {len(rows)} rows, {sum(bool(r['upcs']) for r in rows)} upc, {sum(bool(r['video']) for r in rows)} video")


if __name__ == "__main__":
    main()
