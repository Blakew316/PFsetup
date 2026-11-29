"""Finale DB (finaledb.finalefireworks.com): free public fireworks database (consumer 1.4G, pro, EU) with demo videos.

Product URLs come from the site's sitemap; each product page carries schema.org Product + VideoObject JSON-LD.
Product pages are not cached on disk (42k pages); finished URLs are recorded in the output so a re-run resumes.
Usage: python3 -I sites/finaledb.finalefireworks.com.py [limit]
"""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import json, os, re, sys, time
sys.path.insert(0, _DRIVE_BUILDER)
from pf_builder.sources import PoliteFetcher, Blocked, normalize_gtin

WORK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STORE = "finaledb.finalefireworks.com"
OUT = os.path.join(WORK, "out", STORE + ".jsonl")
DONE = os.path.join(WORK, "logs", STORE + ".done")
SITEMAP = "https://finaledb.com/sitemaps/products/0"

cached = PoliteFetcher(delay=1.2, timeout=30, cache_dir=os.path.join(WORK, "cache"))
live = PoliteFetcher(delay=1.2, timeout=30)


def ld_blocks(html):
    out = []
    for m in re.finditer(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', html, re.S):
        try:
            d = json.loads(m.group(1))
        except Exception:
            continue
        out.extend(d if isinstance(d, list) else [d])
    return out


def parse(url, html):
    blocks = ld_blocks(html)
    prod = next((b for b in blocks if b.get("@type") == "Product"), None)
    if not prod:
        return None
    vid = next((b for b in blocks if b.get("@type") == "VideoObject"), None)
    props = {p.get("name", ""): str(p.get("value", "")) for p in prod.get("additionalProperty") or [] if isinstance(p, dict)}
    brand = prod.get("brand") or {}
    brand = brand.get("name", "") if isinstance(brand, dict) else str(brand)
    imgs = [i for i in (prod.get("image") or []) if "/og/" not in i] if isinstance(prod.get("image"), list) else [prod.get("image") or ""]
    upcs = []
    for k in ("gtin", "gtin12", "gtin13", "gtin14", "gtin8"):
        g = normalize_gtin(str(prod.get(k) or ""))
        if g and g not in upcs:
            upcs.append(g)
    video = ""
    if vid:
        video = vid.get("contentUrl") or vid.get("embedUrl") or ""
        m = re.search(r"(?:embed/|v=|youtu\.be/)([\w-]{11})", video)
        if m and "youtu" in video:
            video = "https://www.youtube.com/watch?v=" + m.group(1)
    crumbs = next((b for b in blocks if b.get("@type") == "BreadcrumbList"), {})
    section = ""
    for it in crumbs.get("itemListElement") or []:
        if it.get("position") == 2:
            section = it.get("name", "")
    shots = next((v for k, v in props.items() if "shot" in k.lower()), "")
    dur = next((v for k, v in props.items() if "duration" in k.lower() or "time" in k.lower()), "")
    return {"store": STORE, "url": url, "name": prod.get("name", ""), "brand": brand,
            "sku": prod.get("sku") or prod.get("mpn") or "", "upcs": upcs, "price": "", "compare_at": "",
            "currency": "USD", "category": props.get("Type", ""), "shots": shots, "duration": dur,
            "description": (prod.get("description") or "")[:600], "video": video, "image": imgs[0] if imgs else "",
            "class": prod.get("category", ""), "section": section, "size": props.get("Size", ""),
            "properties": props}


def main(limit=None):
    sm = cached(SITEMAP)
    urls = re.findall(r"<loc>([^<]+)</loc>", sm)
    done = set(open(DONE).read().split()) if os.path.exists(DONE) else set()
    todo = [u for u in urls if u not in done]
    # consumer items are commonest among the 20- and 13-character ids; 14-character ids are mostly EU/pro imports
    prio = {20: 0, 13: 1, 15: 2, 14: 3}
    todo.sort(key=lambda u: prio.get(len(u.rsplit("/", 1)[1]), 4))
    if limit:
        todo = todo[:limit]
    print(f"{len(urls)} in sitemap, {len(done)} done, {len(todo)} to fetch", flush=True)
    n = 0
    with open(OUT, "a") as out, open(DONE, "a") as dn:
        for u in todo:
            if not live.allowed(u):
                dn.write(u + "\n"); continue
            try:
                html = live(u)
            except Blocked as e:
                print("BLOCKED", e, flush=True); return 2
            except Exception as e:
                print("ERR", u, str(e)[:100], flush=True); continue
            row = parse(u, html)
            if row:
                out.write(json.dumps(row) + "\n"); out.flush()
            dn.write(u + "\n"); dn.flush()
            n += 1
            if n % 200 == 0:
                print(time.strftime("%H:%M:%S"), n, "fetched", flush=True)
    print("DONE", n, flush=True)


if __name__ == "__main__":
    sys.exit(main(int(sys.argv[1]) if len(sys.argv) > 1 else None))
