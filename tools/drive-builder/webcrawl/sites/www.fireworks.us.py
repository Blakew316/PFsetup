"""fireworks.us (Volusion): product URLs (-p/<code>.htm) from sitemap.xml, then each product page's microdata.
robots-disallowed URLs are skipped, not fatal. Price is the case price as shown ("Our Price: $174.80 (2 piece case)")."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import html, json, re, sys
sys.path.insert(0, _DRIVE_BUILDER)
sys.path.insert(0, _HERE_PARENT)
from pf_builder.sources import PoliteFetcher, Blocked, normalize_gtin, youtube_ids, canonical_brand
from crawl import text, shots_of, duration_of, codes_in, wistia_or_vimeo, SKIP_TITLE, CACHE

D = "www.fireworks.us"
OUT = f"{_WORK}/out/{D}.jsonl"

def g(pat, s, flags=re.S | re.I):
    m = re.search(pat, s or "", flags)
    return html.unescape(m.group(1)).strip() if m else ""

def parse(url, page):
    name = text(g(r'<span itemprop="name">(.*?)</span>', page))
    if not name: return None
    code = g(r'<span class="product_code">([^<]+)</span>', page) or g(r'itemprop="sku" content="([^"]+)"', page)
    brand = g(r'itemprop="brand"[^>]*>\s*<meta itemprop="name" content="([^"]*)"', page)
    price = g(r'itemprop="price" content="([0-9.]+)"', page)
    pack = text(g(r'itemprop="price"[^>]*>[^<]*</span>(?:&nbsp;)?\s*\(([^)]{2,40})\)', page))
    m = re.search(r'(?is)<span id="product_description" itemprop="description">(.*?)</span>\s*</div>', page)
    dhtml = m.group(1) if m else ""
    dhtml = re.split(r"(?i)Related Products|Share your knowledge|Be the first to write|Customers who bought", dhtml)[0]
    desc = text(dhtml)
    desc = re.sub(r"^Firework Description and Effects:\s*", "", desc)
    crumbs = re.findall(r'(?is)<a href="/[^"]+-s/\d+\.htm" title="[^"]*">\s*([^<]+)</a>', g(r'(?is)vCSS_breadcrumb_td">(.*?)</b>', page, re.S))
    yt = youtube_ids(dhtml)
    vid = (f"https://www.youtube.com/watch?v={yt[0]}" if len(yt) == 1 else "") or (wistia_or_vimeo(dhtml) if not yt else "")
    ups = []
    for c in re.findall(r'itemprop="gtin\d*" content="(\d+)"', page) + codes_in(desc):
        c = normalize_gtin(c)
        if c and c not in ups: ups.append(c)
    return dict(store=D, url=url, name=name, brand=canonical_brand(brand), sku=code, upcs=ups, price=price, compare_at="",
                currency="USD", category=" > ".join(text(c) for c in crumbs), shots=shots_of(name, desc),
                duration=duration_of(desc), description=desc[:600], video=vid,
                image=g(r'<meta property="og:image" content="([^"]+)"', page), pack=pack)

def main():
    fetch = PoliteFetcher(delay=1.2, timeout=30, cache_dir=CACHE)
    sm = fetch(f"https://{D}/sitemap.xml")
    urls = list(dict.fromkeys(u for u in re.findall(r"<loc>\s*([^<\s]+)", sm) if re.search(r"-p/[^/]+\.htm$", u)))
    print(len(urls), "product URLs", flush=True)
    n = skipped = 0
    rows = []
    if True:
        for i, u in enumerate(urls, 1):
            if not fetch.allowed(u): skipped += 1; print("robots skip", u); continue
            try: page = fetch(u)
            except Blocked as e: print("BLOCKED", e); break
            except Exception as e: print("ERR", u, e); continue
            r = parse(u, page)
            if not r or SKIP_TITLE.search(r["name"]): continue
            rows.append(r); n += 1
            if i % 100 == 0: print(i, n, flush=True)
    import collections
    count = collections.Counter(r["video"] for r in rows if r["video"])
    with open(OUT, "w") as fh:
        for r in rows:
            if r["video"] and count[r["video"]] > 2: r["video"] = ""  # shared clip, not this product's demo
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"DONE {D}: {n} rows, {skipped} robots-skipped")

if __name__ == "__main__":
    main()
