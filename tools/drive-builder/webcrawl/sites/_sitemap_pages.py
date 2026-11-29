"""Product pages listed in a site's own sitemap (Wix /product-page/, Square Online /product/, others).
Each page: JSON-LD Product via crawl.py emit_page; otherwise the page's own og: meta tags (name, description, image),
an item number printed on the page, and a demo video when the page embeds exactly one.
Honours robots.txt Crawl-delay when it is longer than 1.2 s. A video seen on more than 3 pages is dropped (site-wide promo).
Usage: python3 sites/_sitemap_pages.py <domain> <sitemap-url> <url-regex> [store-name]
"""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import collections, html, json, re, sys
WORK = _WORK
sys.path.insert(0, _DRIVE_BUILDER); sys.path.insert(0, WORK)
from pf_builder.sources import PoliteFetcher, Blocked, youtube_ids, normalize_gtin
from crawl import ld_products, emit_page, emit_plain, row, text, sku_in, codes_in, shots_of, duration_of, wistia_or_vimeo

def meta(p, prop):
    m = re.search(r'(?is)<meta[^>]+(?:property|name)=["\']%s["\'][^>]+content=["\']([^"\']*)' % re.escape(prop), p)
    return html.unescape(m.group(1)).strip() if m else ""

def main(domain, smap, rx, store):
    probe = PoliteFetcher(delay=1.2, timeout=30, cache_dir=WORK + "/cache")
    robots = probe._raw(f"https://{domain}/robots.txt") if True else ""
    cd = re.search(r"(?im)^crawl-delay:\s*([\d.]+)", robots)
    fetch = PoliteFetcher(delay=max(1.2, float(cd.group(1)) if cd else 1.2), timeout=30, cache_dir=WORK + "/cache")
    urls, todo, seen = [], [smap], set()
    while todo and len(seen) < 60:  # follow sitemap indexes
        sm = todo.pop(0)
        if sm in seen: continue
        seen.add(sm)
        try: body = fetch(sm)
        except Blocked: raise
        except Exception as e: print("  sitemap", sm, e, flush=True); continue
        locs = [html.unescape(u) for u in re.findall(r"<loc>\s*([^<\s]+)", body)]
        if "<sitemapindex" in body: todo += locs
        else: urls += locs
    urls = [u for u in dict.fromkeys(urls) if re.search(rx, u)]
    print(f"{domain}: {len(urls)} product URLs (delay {fetch.delay}s)", flush=True)
    rows = []
    out = rows.append
    for i, u in enumerate(urls, 1):
        if not fetch.allowed(u): continue
        try: p = fetch(u)
        except Blocked: raise
        except Exception as e: print(f"  {u}: {e}", flush=True); continue
        lds = ld_products(p)
        if lds: emit_page(store, u, p, lds, out); continue
        if emit_plain(store, u, p, out): continue
        name = re.split(r"\s+[|–—-]\s+", meta(p, "og:title"))[0].strip()
        if not name:
            h1 = re.findall(r"(?is)<h1[^>]*>(.*?)</h1>", p)
            name = text(h1[0]) if len(h1) == 1 else ""
        if not name: continue
        body = text(re.sub(r"(?is)<(header|footer|nav|script|style)[^>]*>.*?</\1>", " ", p))
        prices = set(re.findall(r"\$\s?(\d+\.\d\d)", body))
        price = prices.pop() if len(prices) == 1 else ""
        desc = meta(p, "og:description") or meta(p, "description")
        yt = list(dict.fromkeys(youtube_ids(p)))
        out(row(store=store, url=u, name=name, brand="", sku=sku_in(body), upcs=codes_in(body), price=price, compare_at="",
                currency="USD", category="", shots=shots_of(name, desc), duration=duration_of(desc), description=desc[:600],
                video=(f"https://www.youtube.com/watch?v={yt[0]}" if len(yt) == 1 else "") or wistia_or_vimeo(p if not yt else ""),
                image=meta(p, "og:image"), _yt=yt))
        if i % 100 == 0: print(f"  {i} pages, {len(rows)} rows", flush=True)
    return rows

if __name__ == "__main__":
    domain, smap, rx = sys.argv[1:4]
    store = sys.argv[4] if len(sys.argv) > 4 else domain
    rows, status = [], "DONE"
    try: rows = main(domain, smap, rx, store)
    except Blocked as e: status = f"BLOCKED ({e})"
    for r in rows:  # some POS-driven shops put the retail barcode in the sku field
        c = normalize_gtin(r.get("sku") or "") if re.fullmatch(r"\d{12,14}", r.get("sku") or "") else ""
        if c:
            r["sku"] = ""
            if c not in r["upcs"]: r["upcs"].append(c)
    # a page with several YouTube embeds: keep the one that is not repeated site-wide
    yc = collections.Counter(y for r in rows for y in r.get("_yt") or [])
    for r in rows:
        own = [y for y in r.pop("_yt", None) or [] if yc[y] <= 3]
        if not r.get("video") and len(own) == 1: r["video"] = f"https://www.youtube.com/watch?v={own[0]}"
        if "byline" in sys.argv[5:] and not r.get("brand"):
            m = re.match(r"(.+?)\s+by\s+(.+?)[\u2122\u00ae]*$", r["name"])
            if m: r["name"], r["brand"] = m.group(1).strip(), m.group(2).strip()
    vc = collections.Counter(r["video"] for r in rows if r.get("video"))
    with open(f"{WORK}/out/{store}.jsonl", "w") as fh:
        for r in rows:
            if r.get("video") and vc[r["video"]] > 3: r["video"] = ""
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"{status} {store}: {len(rows)} rows", flush=True)
