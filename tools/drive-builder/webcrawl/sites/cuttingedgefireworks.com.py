"""cuttingedgefireworks.com (Cutting Edge Fireworks, maker/importer) - WordPress + Elementor + JetEngine.

Products are the `fire-product` post type: listed through /wp-json/wp/v2/fire-product, categories through
/wp-json/wp/v2/firework-category. Each product page carries "SKU: <item #>", "Case Pack: ..", a featured image
(wp-image-<featured_media>) and an Elementor video widget with the product's YouTube demo.
No prices or barcodes are shown.  Usage: python3 sites/cuttingedgefireworks.com.py
"""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import collections, html, json, re, sys
sys.path.insert(0, _DRIVE_BUILDER)
sys.path.insert(0, _HERE_PARENT)
from pf_builder.sources import PoliteFetcher, Blocked, normalize_gtin, youtube_ids, canonical_brand
from crawl import text, shots_of, duration_of, codes_in

W = _WORK
DOMAIN = "cuttingedgefireworks.com"
BASE = "https://" + DOMAIN
OUT = f"{W}/out/{DOMAIN}.jsonl"
fetch = PoliteFetcher(delay=1.2, timeout=30, cache_dir=W + "/cache")
log = lambda *a: print(*a, flush=True)


def get_json(url):
    if not fetch.allowed(url):
        raise RuntimeError("robots disallows " + url)
    return json.loads(fetch(url))


def main(limit=None):
    cats = {c["id"]: html.unescape(c["name"]) for c in get_json(f"{BASE}/wp-json/wp/v2/firework-category?per_page=100")}
    posts, page = [], 1
    while True:
        try:
            batch = get_json(f"{BASE}/wp-json/wp/v2/fire-product?per_page=100&page={page}")
        except Blocked:
            raise
        except Exception as e:  # WP answers 400 past the last page
            log("listing stop:", page, e); break
        if not batch: break
        posts += batch; page += 1
        if len(batch) < 100: break
    log(f"{len(posts)} fire-product posts")
    rows = []
    for i, p in enumerate(posts[:limit], 1):
        url = p["link"]
        name = text(p["title"]["rendered"])
        desc = text(p["content"]["rendered"])
        cat_names = [cats.get(c, "") for c in p.get("firework-category") or []]
        cat_names = [c for c in cat_names if c and c != "New Product"] + [c for c in cat_names if c == "New Product"]
        sku, pack, video, image = "", "", "", ""
        try:
            if fetch.allowed(url):
                pg = fetch(url)
                m = re.search(r">\s*SKU:\s*([^<]+?)\s*<", pg)
                sku = html.unescape(m.group(1)).strip() if m else ""
                m = re.search(r">\s*Case Pack:\s*([^<]+?)\s*<", pg)
                pack = html.unescape(m.group(1)).strip() if m else ""
                vids = []
                for s in re.findall(r'data-settings="([^"]*)"', pg):
                    s = html.unescape(s)
                    if "youtube_url" in s or "vimeo_url" in s or "hosted_url" in s:
                        try: d = json.loads(s)
                        except Exception: continue
                        v = d.get("youtube_url") or d.get("vimeo_url") or (d.get("hosted_url") or {}).get("url") or ""
                        if v: vids.append(v)
                yt = youtube_ids(" ".join(vids))
                if len(set(yt)) == 1:
                    video = f"https://www.youtube.com/watch?v={yt[0]}"
                elif len(vids) == 1:
                    video = vids[0]
                fm = p.get("featured_media")
                m = fm and re.search(rf'<img[^>]+src="([^"]+)"[^>]+wp-image-{fm}\b', pg)
                image = m.group(1) if m else ""
        except Blocked:
            raise
        except Exception as e:
            log("  page", url, e)
        body = f"{name} {desc}"
        rows.append(dict(store=DOMAIN, url=url, name=name, brand=canonical_brand("Cutting Edge Fireworks"), sku=sku,
                         upcs=codes_in(desc), price="", compare_at="", currency="USD", category=", ".join(cat_names),
                         shots=shots_of(name, desc), duration=duration_of(desc), description=desc[:600], video=video,
                         image=image, case_pack=pack))
        if i % 50 == 0: log(f"  {i}/{len(posts)}")
    # a video repeated on several products is a promo, not a demo
    n = collections.Counter(r["video"] for r in rows if r["video"])
    for r in rows:
        if r["video"] and n[r["video"]] > 2: r["video"] = ""
    # the site prints the same SKU on several different products (data-entry copies); keep it only where the
    # product's own image file is named after that SKU, otherwise leave sku empty and keep the printed value aside
    for r in rows:
        if re.search(r"(?i)e\+\d", r["sku"]):  # an Excel-mangled number ("8.14527E+11"), not an item number
            r["sku_printed"], r["sku"] = r["sku"], ""
    nm = lambda r: re.sub(r"[^a-z0-9]", "", r["name"].lower())
    # the same product posted twice (same SKU, same name): keep the fuller post
    best = {}
    for r in rows:
        k = (r["sku"], nm(r)) if r["sku"] else id(r)
        score = sum(bool(r[f]) for f in ("video", "image", "description", "shots"))
        if k not in best or score > best[k][0]: best[k] = (score, r)
    keep = {id(v[1]) for v in best.values()}
    log(f"dropped {len(rows) - len(keep)} duplicate posts")
    rows = [r for r in rows if id(r) in keep]
    groups = collections.defaultdict(list)
    for r in rows:
        if r["sku"]: groups[r["sku"]].append(r)
    for sku, g in groups.items():
        if len(g) < 2: continue
        names = {nm(r) for r in g}
        same = all(a.startswith(b) or b.startswith(a) for a in names for b in names)
        for r in g:
            if not same and not r["image"].rsplit("/", 1)[-1].startswith(sku):
                r["sku_printed"], r["sku"] = r["sku"], ""
    with open(OUT, "w") as f:
        for r in rows: f.write(json.dumps(r) + "\n")
    log(f"DONE {DOMAIN}: {len(rows)} rows")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else None)
