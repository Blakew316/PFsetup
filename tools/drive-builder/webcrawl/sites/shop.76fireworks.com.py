"""Spirit of '76 shop: product pages are a script-built app and its data feed (/spirit-api/) is disallowed by
robots.txt for our user agent, so only the product sitemap is read: each URL carries the item number and name."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import json, re, sys, urllib.parse, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import crawl
from pf_builder.sources import PoliteFetcher
f = PoliteFetcher(delay=1.2, cache_dir=crawl.CACHE)
body = f("https://shop.76fireworks.com/sitemap_products.xml")
urls = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", body)
n = 0
with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "out", "shop.76fireworks.com.jsonl"), "w") as out:
    for u in urls:
        slug = urllib.parse.unquote(u.rstrip("/").rsplit("/", 1)[-1])
        m = re.match(r"([A-Za-z]{1,5}\d{2,6}[A-Za-z]{0,3})-(.+)$", slug)
        if not m: continue
        sku, name = m.group(1).upper(), m.group(2).replace("-", " ").strip()
        out.write(json.dumps({"store": "shop.76fireworks.com", "url": u, "name": name, "brand": "", "sku": sku, "upcs": [],
                              "price": "", "compare_at": "", "currency": "USD", "category": "", "shots": crawl.shots_of(name),
                              "duration": "", "description": "", "video": "", "image": "", "source_note": "sitemap only"}) + "\n")
        n += 1
print(n, "products from the sitemap of", len(urls), "URLs")
