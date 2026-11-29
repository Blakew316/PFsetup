"""WooCommerce catalogue sites with no Store API, no sitemap and no prices (fireworkssuperstoresc.com,
myfireworkssuperstore.com - same template). Product URLs are gathered from the site's own /product-category/ pages
(and their /page/N/ pagination); each product page gives name, category, description and image.
Usage: python3 sites/_woo_catalog_only.py <domain>   (writes out/<domain>.jsonl)"""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import html, json, re, sys, urllib.parse
WORK = _WORK
sys.path.insert(0, _DRIVE_BUILDER); sys.path.insert(0, WORK)
from pf_builder.sources import PoliteFetcher, Blocked, youtube_ids
from crawl import row, text, shots_of, duration_of, sku_in, codes_in, SKIP_TITLE

def links(page, base, pat):
    return [urllib.parse.urljoin(base, html.unescape(h)).split("#")[0] for h in re.findall(r'href="([^"]+)"', page) if re.search(pat, h)]

def main(domain):
    fetch = PoliteFetcher(delay=1.2, timeout=40, cache_dir=WORK + "/cache")
    base = f"https://{domain}/"
    home = fetch(base)
    cats = list(dict.fromkeys(l for l in links(home, base, r"/product-category/") if "?" not in l))
    prods, seen = [], set()
    while cats:
        c = cats.pop(0)
        if c in seen or not fetch.allowed(c): continue
        seen.add(c)
        try: p = fetch(c)
        except Blocked: raise
        except Exception as e: print(" ", c, e, flush=True); continue
        prods += [l for l in links(p, c, r"/product/[^/]+/?$")]
        cats += [l for l in links(p, c, r"/product-category/.*(/page/\d+/?)?$") if "?" not in l and l not in seen]
    prods = list(dict.fromkeys(prods))
    print(f"{domain}: {len(seen)} category pages, {len(prods)} products", flush=True)
    n = 0
    with open(f"{WORK}/out/{domain}.jsonl", "w") as fh:
        for u in prods:
            if not fetch.allowed(u): continue
            try: p = fetch(u)
            except Blocked: raise
            except Exception as e: print(" ", u, e, flush=True); continue
            name = text((re.search(r'(?is)<h1[^>]*class="[^"]*product_title[^"]*"[^>]*>(.*?)</h1>', p) or re.search(r"(?is)<h1[^>]*>(.*?)</h1>", p) or [0, ""])[1])
            if not name or SKIP_TITLE.search(name): continue
            cat = text((re.search(r'(?is)class="posted_in"[^>]*>(.*?)</span>', p) or [0, ""])[1]).replace("Category:", "").replace("Categories:", "").strip()
            dm = re.search(r'(?is)id="tab-description"[^>]*>(.*?)</div>', p) or re.search(r'(?is)class="[^"]*short-description[^"]*"[^>]*>(.*?)</div>', p)
            desc = text(dm.group(1)) if dm else ""
            desc = re.sub(r"^Description\s*", "", desc)
            img = (re.search(r'(?is)<meta property="og:image" content="([^"]+)"', p) or re.search(r'(?is)class="woocommerce-product-gallery__image"[^>]*>\s*<a href="([^"]+)"', p) or [0, ""])[1]
            price = (re.search(r'(?is)<p class="price">.*?([\d,]+\.\d\d)', p) or [0, ""])[1].replace(",", "")
            yt = list(dict.fromkeys(youtube_ids(dm.group(1) if dm else "")))
            fh.write(json.dumps(row(store=domain, url=u, name=name, brand="", sku=sku_in(text(p)), upcs=codes_in(desc), price=price,
                     compare_at="", currency="USD", category=cat, shots=shots_of(name, desc), duration=duration_of(desc),
                     description=desc[:600], video=f"https://www.youtube.com/watch?v={yt[0]}" if len(yt) == 1 else "", image=img),
                     ensure_ascii=False) + "\n"); n += 1
    print(f"DONE {domain}: {n} rows", flush=True)

if __name__ == "__main__":
    try: main(sys.argv[1])
    except Blocked as e: print("BLOCKED", sys.argv[1], e, flush=True)
