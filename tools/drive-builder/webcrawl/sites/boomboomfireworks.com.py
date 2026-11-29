"""Boom Boom Fireworks (Mineral Point, WI; CE Phoenix Cart shop) -> out/boomboomfireworks.com.jsonl

Category pages /shop/index.php?cPath=N[&page=k] link product_info.php?products_id=N; the product page shows
<h1> name, a brand line (div.h4.text-secondary), span.productPrice, description and a per-product YouTube embed.
products_id is the shop's own id (kept as site_id, not as sku). Usage: python3 sites/boomboomfireworks.com.py
"""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import html, json, re, sys
WORK = _WORK
sys.path.insert(0, _DRIVE_BUILDER); sys.path.insert(0, WORK)
from pf_builder.sources import PoliteFetcher, Blocked, youtube_ids, canonical_brand
from crawl import text, shots_of, duration_of

DOMAIN = "boomboomfireworks.com"
SHOP = "https://boomboomfireworks.com/shop/"


def log(m): print(m, flush=True)


def get(fetch, u):
    if not fetch.allowed(u): return ""
    try: return fetch(u)
    except Blocked: raise
    except Exception as e: log(f"  {u}: {e}"); return ""


def main():
    fetch = PoliteFetcher(delay=1.2, timeout=30, cache_dir=WORK + "/cache")
    home = get(fetch, SHOP)
    todo = list(dict.fromkeys(re.findall(r'href="(?:https://boomboomfireworks\.com/shop/)?index\.php\?cPath=([0-9_]+)"', home)))
    seen, pids, catname = set(), {}, {}
    while todo:
        c = todo.pop(0)
        if c in seen: continue
        seen.add(c)
        page = 1
        while page < 60:
            p = get(fetch, f"{SHOP}index.php?cPath={c}" + (f"&sort=1a&page={page}" if page > 1 else ""))
            if not p: break
            h = re.search(r"(?is)<h1[^>]*>(.*?)</h1>", p)
            catname.setdefault(c, text(h.group(1)) if h else c)
            for sub in re.findall(r'index\.php\?cPath=([0-9_]+)"', p):
                if sub.startswith(c + "_") and sub not in seen: todo.append(sub)
            ids = re.findall(r"products_id=(\d+)", p)
            for i in ids: pids.setdefault(i, c)
            if f"page={page + 1}" not in html.unescape(p): break
            page += 1
    log(f"{DOMAIN}: {len(seen)} categories, {len(pids)} products")
    n = 0
    with open(f"{WORK}/out/{DOMAIN}.jsonl", "w") as fh:
        for pid in sorted(pids, key=int):
            u = f"{SHOP}product_info.php?products_id={pid}"
            p = get(fetch, u)
            h = re.search(r"(?is)<h1[^>]*>(.*?)</h1>", p or "")
            if not h: continue
            name = text(h.group(1))
            br = re.search(r'<div class="h4 text-secondary mb-0">([^<]+)</div>', p)
            pr = re.search(r'class="productPrice">\s*\$?([0-9.,]+)', p)
            d = re.search(r'(?is)og:description" content="([^"]*)"', p)
            body = text(re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", p))
            dm = re.search(r"Add To Cart\s+(.*?)\s+(?:Product Video:|About Us)", body)
            desc = dm.group(1) if dm else (html.unescape(d.group(1)) if d else "")
            yt = list(dict.fromkeys(youtube_ids(p)))
            img = re.search(r'og:image" content="([^"]+)"', p)
            fh.write(json.dumps(dict(
                store=DOMAIN, url=u, name=name, brand=canonical_brand(text(br.group(1))) if br else "", sku="", upcs=[],
                price=pr.group(1).replace(",", "") if pr else "", compare_at="", currency="USD",
                category=catname.get(pids[pid], ""), shots=shots_of(name, desc), duration=duration_of(desc),
                description=desc[:600], video=f"https://www.youtube.com/watch?v={yt[0]}" if len(yt) == 1 else "",
                image=img.group(1) if img else "", site_id=pid), ensure_ascii=False) + "\n")
            n += 1
    log(f"DONE {DOMAIN}: {n} rows")


if __name__ == "__main__":
    try: main()
    except Blocked as e: print(f"BLOCKED {DOMAIN}: {e}", flush=True)
