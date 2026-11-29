"""Clean-up for the third-pass site files listed in p7/mystores.txt (run after the crawls finish):
- drop rows whose name is a generic page title (Products, Shop, Home ...) or empty
- one row per URL+name (spider/sitemap duplicates)
- a video URL shared by more than 6 rows of one store is a site-wide/promo video: blank it
Rewrites out/<store>.jsonl in place."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import collections, json, re, sys
WORK = _WORK
GENERIC = re.compile(r"(?i)^(products?|shop|store|home|fireworks|catalog|all products|online store|our products|page not found|404.*)$")
for store in [l.strip() for l in open(sys.argv[1]) if l.strip()]:
    p = f"{WORK}/out/{store}.jsonl"
    try: rows = [json.loads(l) for l in open(p)]
    except FileNotFoundError: print(store, "missing"); continue
    out, seen = [], set()
    for r in rows:
        nm = (r.get("name") or "").strip()
        if not nm or GENERIC.match(nm): continue
        k = (r.get("url"), nm.lower())
        if k in seen: continue
        seen.add(k); out.append(r)
    vc = collections.Counter(r.get("video") for r in out if r.get("video"))
    blanked = 0
    for r in out:
        if r.get("video") and vc[r["video"]] > 6: r["video"] = ""; blanked += 1
    with open(p, "w") as fh:
        for r in out: fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"{store}: {len(rows)} -> {len(out)} rows, {blanked} promo videos blanked")
