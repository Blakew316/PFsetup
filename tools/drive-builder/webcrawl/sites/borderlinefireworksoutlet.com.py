"""borderlinefireworksoutlet.com (also used for littlejsfireworks.com: pass the domain): WooCommerce Store API, but attribute terms come back as plain strings.
Normalise them to {"name": ...} and run crawl.py's woo extraction. Writes out/borderlinefireworksoutlet.com.jsonl"""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import json, sys
WORK = _WORK
sys.path.insert(0, _DRIVE_BUILDER); sys.path.insert(0, WORK)
from pf_builder.sources import PoliteFetcher, Blocked
import crawl

class Fix:
    def __init__(self, f): self.f = f
    def allowed(self, u): return self.f.allowed(u)
    def __call__(self, u):
        t = self.f(u)
        if "/wc/store/" not in u: return t
        d = json.loads(t)
        for p in d if isinstance(d, list) else []:
            p["attributes"] = [a if isinstance(a, dict) else {"name": str(a), "terms": []} for a in p.get("attributes") or []]
            for a in p["attributes"]:
                a["terms"] = [x if isinstance(x, dict) else {"name": str(x)} for x in a.get("terms") or []]
            p["categories"] = [c if isinstance(c, dict) else {"name": str(c)} for c in p.get("categories") or []]
            p["images"] = [i if isinstance(i, dict) else {"src": str(i)} for i in p.get("images") or []]
        return json.dumps(d)

if __name__ == "__main__":
    domain = sys.argv[1] if len(sys.argv) > 1 else "borderlinefireworksoutlet.com"
    fetch = Fix(PoliteFetcher(delay=1.2, timeout=30, cache_dir=WORK + "/cache"))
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
