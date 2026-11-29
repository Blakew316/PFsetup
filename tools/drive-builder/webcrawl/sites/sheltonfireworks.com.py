"""Shelton Fireworks (MO/IN/SC/AL warehouses) catalogue -> out/sheltonfireworks.com.jsonl

The site's catalogue is the Ultimate Product Catalogue plugin; its own REST routes
/wp-json/wp/v2/upcp_product and /wp-json/wp/v2/upcp-product-category list every item
(title, category, image, optional video div). No prices, item numbers or barcodes are published.
Usage: python3 sites/sheltonfireworks.com.py
"""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import html, json, re, sys
WORK = _WORK
sys.path.insert(0, _DRIVE_BUILDER); sys.path.insert(0, WORK)
from pf_builder.sources import PoliteFetcher, Blocked, youtube_ids
from crawl import text, shots_of, duration_of, wistia_or_vimeo

DOMAIN = "sheltonfireworks.com"
BASE = "https://" + DOMAIN


def jget(fetch, url):
    t = fetch(url)
    return json.loads(t[t.index("["):]) if "[" in t else []


def main():
    fetch = PoliteFetcher(delay=1.2, timeout=30, cache_dir=WORK + "/cache")
    cats = {}
    for pg in range(1, 10):
        cs = jget(fetch, f"{BASE}/wp-json/wp/v2/upcp-product-category?per_page=100&page={pg}")
        for c in cs: cats[c["id"]] = html.unescape(c["name"])
        if len(cs) < 100: break
    n = 0
    with open(f"{WORK}/out/{DOMAIN}.jsonl", "w") as fh:
        for pg in range(1, 50):
            u = f"{BASE}/wp-json/wp/v2/upcp_product?per_page=100&page={pg}"
            if not fetch.allowed(u): break
            try: ps = jget(fetch, u)
            except Blocked: raise
            except Exception as e: print(f"  {u}: {e}", flush=True); break
            for p in ps:
                c = p.get("content", {}).get("rendered", "")
                name = text(p["title"]["rendered"])
                img = re.search(r'class="ewd-upcp-product-image"\s+src="([^"]+)"', c)
                vdiv = re.search(r"(?s)ewd-upcp-single-product-main-video'>(.*?)</div>", c)
                vb = vdiv.group(1) if vdiv else ""
                yt = list(dict.fromkeys(youtube_ids(vb)))
                vid = f"https://www.youtube.com/watch?v={yt[0]}" if len(yt) == 1 else wistia_or_vimeo(vb)
                desc = re.search(r"(?s)ewd-upcp-single-product-description'>(.*?)</div>", c)
                desc = text(desc.group(1)) if desc else ""
                fh.write(json.dumps(dict(
                    store=DOMAIN, url=p["link"], name=name, brand="", sku="", upcs=[], price="", compare_at="",
                    currency="USD", category=" / ".join(cats.get(i, "") for i in p.get("upcp-product-category", [])),
                    shots=shots_of(name, desc), duration=duration_of(desc), description=desc[:600], video=vid,
                    image=img.group(1) if img else ""), ensure_ascii=False) + "\n")
                n += 1
            if len(ps) < 100: break
    print(f"DONE {DOMAIN}: {n} rows", flush=True)


if __name__ == "__main__":
    try: main()
    except Blocked as e: print(f"BLOCKED {DOMAIN}: {e}", flush=True)
