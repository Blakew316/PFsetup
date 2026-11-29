"""Wholesale Fireworks (PA retail chain, WordPress + JetEngine): products are the 'firework' post type.
List via /wp-json/wp/v2/firework, then each product page for the store's own SKU (kept as store_sku; it is not a maker item number) and its Wistia demo. The site shows no prices."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import html, json, re, sys, collections
sys.path.insert(0, _DRIVE_BUILDER)
sys.path.insert(0, _HERE_PARENT)
from pf_builder.sources import PoliteFetcher, Blocked, normalize_gtin, youtube_ids
from crawl import text, shots_of, duration_of, codes_in, CACHE

D = "wholesalefireworks.com"
OUT = f"{_WORK}/out/{D}.jsonl"

def parse(page):
    sku = (re.search(r"jet-listing-dynamic-field__content\">\s*SKU:\s*([^<]+)<", page) or [None, ""])[1].strip()
    fields = [text(f) for f in re.findall(r'jet-listing-dynamic-field__content">(.*?)</div>', page, re.S)]
    wis = list(dict.fromkeys(re.findall(r"wistia_async_(\w{8,12})", page)))
    yt = youtube_ids(page)
    imgs = [u for u in re.findall(r'<img[^>]+src="(https://wholesalefireworks\.com/wp-content/uploads/[^"]+)"', page)
            if not re.search(r"(?i)logo|icon|badge|banner", u)]
    return sku, fields, wis, yt, imgs

def main(limit=None):
    fetch = PoliteFetcher(delay=1.2, timeout=60, cache_dir=CACHE)
    posts, page = [], 1
    while True:
        u = f"https://{D}/wp-json/wp/v2/firework?per_page=100&page={page}"
        try: batch = json.loads(fetch(u))
        except Blocked: raise
        except Exception as e: print("list end", page, e); break
        if not isinstance(batch, list) or not batch: break
        posts += batch; page += 1
        if len(batch) < 100: break
    print(len(posts), "firework posts", flush=True)
    cats = {}
    try:
        for c in json.loads(fetch(f"https://{D}/wp-json/wp/v2/firework-category?per_page=100")):
            cats[c["id"]] = html.unescape(c["name"])
    except Blocked: raise
    except Exception as e: print("cats", e)
    rows = []
    for i, p in enumerate(posts[:limit], 1):
        url = p["link"]
        if not fetch.allowed(url): continue
        try: pg = fetch(url)
        except Blocked: raise
        except Exception as e: print("ERR", url, e); continue
        sku, fields, wis, yt, imgs = parse(pg)
        name = html.unescape(p["title"]["rendered"]).strip()
        desc = text(p.get("content", {}).get("rendered", ""))
        vid = f"https://fast.wistia.net/embed/iframe/{wis[0]}" if len(wis) == 1 else (f"https://www.youtube.com/watch?v={yt[0]}" if len(yt) == 1 and not wis else "")
        cat = ", ".join(cats.get(c, "") for c in p.get("firework-category") or [] if cats.get(c))
        rows.append(dict(store=D, url=url, name=name, brand="", sku="", store_sku=sku, upcs=codes_in(desc), price="", compare_at="",
                         currency="USD", category=cat, shots=shots_of(name, desc, " ".join(fields)), duration=duration_of(desc),
                         description=desc[:600], video=vid, image=imgs[0] if imgs else ""))
        if i % 100 == 0: print(i, flush=True)
    # a Wistia id repeated on several products is a site-wide clip, not a demo
    count = collections.Counter(r["video"] for r in rows if r["video"])
    with open(OUT, "w") as fh:
        for r in rows:
            if r["video"] and count[r["video"]] > 2: r["video"] = ""
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"DONE {D}: {len(rows)} rows")

if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else None)
