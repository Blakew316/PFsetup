"""BigCommerce stores whose robots.txt names no sitemap: read /xmlsitemap.php (type=products pages),
then parse each product page with crawl.py's emit_page / emit_plain.
Usage: python3 sites/_bigcommerce.py <domain>   (writes out/<domain>.jsonl)
"""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import html, json, re, sys
WORK = _WORK
sys.path.insert(0, _DRIVE_BUILDER); sys.path.insert(0, WORK)
from pf_builder.sources import PoliteFetcher, Blocked
from crawl import ld_products, emit_page, emit_plain


def main(domain):
    fetch = PoliteFetcher(delay=1.2, timeout=30, cache_dir=WORK + "/cache")
    base = "https://" + domain
    idx = fetch(base + "/xmlsitemap.php")
    subs = [html.unescape(l) for l in re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", idx)]
    prod_maps = [s for s in subs if "type=products" in s] or [base + "/xmlsitemap.php?type=products&page=1"]
    urls = []
    for s in prod_maps:
        urls += [html.unescape(l) for l in re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", fetch(s))]
    urls = list(dict.fromkeys(urls))
    print(f"{domain}: {len(urls)} product URLs", flush=True)
    n = 0
    with open(f"{WORK}/out/{domain}.jsonl", "w") as fh:
        def out(r):
            nonlocal n
            fh.write(json.dumps(r, ensure_ascii=False) + "\n"); fh.flush(); n += 1
        for i, u in enumerate(urls, 1):
            if not fetch.allowed(u): continue
            try: p = fetch(u)
            except Blocked: raise
            except Exception as e: print(f"  {u}: {e}", flush=True); continue
            lds = ld_products(p)
            if lds: emit_page(domain, u, p, lds, out)
            else: emit_plain(domain, u, p, out)
            if i % 100 == 0: print(f"  {i} pages, {n} rows", flush=True)
    print(f"DONE {domain}: {n} rows", flush=True)


if __name__ == "__main__":
    try: main(sys.argv[1])
    except Blocked as e: print(f"BLOCKED {sys.argv[1]}: {e}", flush=True)
