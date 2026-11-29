"""WooCommerce shops whose Store API answers only at the older path /wp-json/wc/store/products (no /v1/).
Same extraction as crawl.py's woo mode. Usage: python3 sites/_woo_legacy.py <domain>  (writes out/<domain>.jsonl)
"""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import json, sys
WORK = _WORK
sys.path.insert(0, _DRIVE_BUILDER); sys.path.insert(0, WORK)
from pf_builder.sources import PoliteFetcher, Blocked
import crawl

class Legacy:
    def __init__(self, f): self.f = f
    def allowed(self, u): return self.f.allowed(u.replace("/wc/store/v1/", "/wc/store/"))
    def __call__(self, u): return self.f(u.replace("/wc/store/v1/", "/wc/store/"))

if __name__ == "__main__":
    domain = sys.argv[1]
    fetch = Legacy(PoliteFetcher(delay=1.2, timeout=30, cache_dir=WORK + "/cache"))
    n = 0
    with open(f"{WORK}/out/{domain}.jsonl", "w") as fh:
        def out(r):
            global n; n += 1
            fh.write(json.dumps(r, ensure_ascii=False) + "\n"); fh.flush()
        try:
            crawl.crawl_woo(domain, out, fetch, lambda m: print(m, flush=True))
            print(f"DONE {domain}: {n} rows", flush=True)
        except Blocked as e:
            print(f"BLOCKED {domain} after {n} rows: {e}", flush=True)
