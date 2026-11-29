"""Atomic Fireworks (Joomla; importer of Cherry Bomb / M-80 brands) -> out/atomicfireworks.com.jsonl

STOPPED SITE: atomicfireworks.com intermittently serves a "One moment, please..." JavaScript
challenge page (a bot check) instead of content - including for robots.txt - so per the hard rules
this script makes NO new requests. It only reads product pages already in the shared cache from the
earlier polite crawl, and skips cached challenge pages and pages that were never cached.

Product pages: /<catid>-<cat>/[<sub>/]<id>-<slug>. Article body: an image linked to the demo on
YouTube (youtu.be/<id>), then "Item#:RC218", "Packed:", "Size:" and a description. No prices, no UPCs.
Item# is Atomic's own item number (printed on its boxes), so it is kept as sku.
Usage: python3 sites/atomicfireworks.com.py
"""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import hashlib, html, json, os, re, sys
WORK = _WORK
sys.path.insert(0, _DRIVE_BUILDER); sys.path.insert(0, WORK)
from pf_builder.sources import youtube_ids
from crawl import text, shots_of, duration_of, codes_in, SKIP_TITLE

DOMAIN = "atomicfireworks.com"
BASE = "https://" + DOMAIN
CACHE = WORK + "/cache"


def cached(url):
    p = os.path.join(CACHE, hashlib.sha256(url.encode()).hexdigest()[:32] + ".txt")
    return open(p, encoding="utf-8").read() if os.path.exists(p) else None


def challenge(page):
    return "One moment, please" in page[:3000]


def field(body, label):
    m = re.search(rf"(?i){label}\s*:\s*([^\n]+)", body)
    return m.group(1).strip() if m else ""


def parse(url, page):
    name = re.search(r'(?s)<h1 class="article-title"[^>]*>(.*?)</h1>', page)
    if not name: return None
    name = text(name.group(1))
    cat = re.search(r'(?s)itemprop="genre">(.*?)</a>', page)
    sec = re.search(r'(?s)<section class="article-content[^"]*"[^>]*>(.*?)</section>', page)
    if not sec: return None
    body_html = sec.group(1)
    body = html.unescape(re.sub(r"(?s)<[^>]+>", "", re.sub(r"(?i)<br\s*/?>|</p>", "\n", body_html)))
    mi = re.search(r"(?i)\bite[mn]\s*#\s*:?\s*([A-Z]{1,4}\s?-?\d[A-Z0-9\-]*)", body)
    item = re.sub(r"\s+", "", mi.group(1)).upper() if mi else ""
    yt = list(dict.fromkeys(youtube_ids(body_html)))
    img = re.search(r'<img[^>]+src="([^"]+)"', body_html)
    desc_lines = [l.strip() for l in body.splitlines() if l.strip() and not re.match(r"(?i)(item\s*#|packed|size)\s*:", l.strip())]
    desc = re.sub(r"(?i)^\s*ite[mn]\s*#\s*:?\s*[A-Z]{1,4}\s?-?\d[A-Z0-9\-]*\s*", "", " ".join(desc_lines))
    return dict(store=DOMAIN, url=url, name=name, brand="Atomic Fireworks", sku=item if re.search(r"\d", item) else "",
                upcs=codes_in(body), price="", compare_at="", currency="USD", category=text(cat.group(1)) if cat else "",
                shots=shots_of(name, desc), duration=duration_of(desc), description=desc[:600],
                video=f"https://www.youtube.com/watch?v={yt[0]}" if len(yt) == 1 else "",
                image=(BASE + img.group(1) if img and img.group(1).startswith("/") else (img.group(1) if img else "")),
                packed=field(body, "Packed"), size=field(body, "Size"))


def main():
    sm = cached(BASE + "/sitemap.xml") or ""
    urls = [html.unescape(u) for u in re.findall(r"<loc>\s*([^<]+?)\s*</loc>", sm)]
    prod = [u for u in urls if re.match(rf"{BASE}/\d+-[^/]+/(?:[^/]+/)*\d+-[^/]+$", u)]
    rows, chal, missing = [], 0, 0
    for u in prod:
        page = cached(u)
        if page is None: missing += 1; continue
        if challenge(page): chal += 1; continue
        r = parse(u, page)
        # category index articles (a list of item names, no picture, no Item#) are not products
        if r and not SKIP_TITLE.search(r["name"]) and (r["sku"] or r["image"]): rows.append(r)
    # the same item can sit in several categories (e.g. New Items + its own category): keep one row per Item#
    seen, out = set(), []
    for r in rows:
        k = r["sku"] or r["url"]
        if k in seen: continue
        seen.add(k); out.append(r)
    with open(f"{WORK}/out/{DOMAIN}.jsonl", "w") as f:
        for r in out: f.write(json.dumps(r) + "\n")
    print(f"DONE {DOMAIN}: {len(prod)} product URLs in sitemap; {len(out)} rows from cache; "
          f"{chal} cached challenge pages, {missing} never fetched (site stopped: bot check); "
          f"{sum(bool(r['sku']) for r in out)} sku, {sum(bool(r['video']) for r in out)} video")


if __name__ == "__main__":
    main()
