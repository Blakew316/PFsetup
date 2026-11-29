"""US Wholesale Fireworks (BigCommerce): product URLs from xmlsitemap.php?type=products, then each product page:
h1[data-product-title], BCData product_attributes (sku, upc, price), brand link, Overview tab (description + Vimeo demo)."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import html, json, re, sys, collections
sys.path.insert(0, _DRIVE_BUILDER)
sys.path.insert(0, _HERE_PARENT)
from pf_builder.sources import PoliteFetcher, Blocked, normalize_gtin, youtube_ids, canonical_brand
from crawl import text, shots_of, duration_of, codes_in, wistia_or_vimeo, SKIP_TITLE, CACHE

D = "uswholesalefireworks.com"
OUT = f"{_WORK}/out/{D}.jsonl"

def g(pat, s, flags=re.S | re.I):
    m = re.search(pat, s or "", flags)
    return html.unescape(m.group(1)).strip() if m else ""

def bcdata(page):
    m = re.search(r"var BCData = (\{.*?\});\s*</script>", page, re.S)
    if not m: return {}
    try: return json.loads(m.group(1)).get("product_attributes") or {}
    except Exception: return {}

def parse(url, page):
    name = text(g(r'<h1 class="product-title"[^>]*data-product-title[^>]*>(.*?)</h1>', page))
    if not name: return None
    a = bcdata(page)
    brand = text(g(r'<a class="product-brand"[^>]*>(.*?)</a>', page))
    m = re.search(r'(?is)<div class="tab-product-description">(.*?)<!-- snippet location product_description', page) or \
        re.search(r'(?is)<div class="tab-product-description">(.*?)</div>\s*</div>', page)
    dh = m.group(1) if m else ""
    desc = text(dh)
    yt = youtube_ids(dh)
    vid = (f"https://www.youtube.com/watch?v={yt[0]}" if len(yt) == 1 else "") or (wistia_or_vimeo(dh) if not yt else "")
    if not vid:
        vt = list(dict.fromkeys(re.findall(r'data-video-id="([\w-]{11})"', page)))  # BigCommerce product videos block
        if len(vt) == 1: vid = f"https://www.youtube.com/watch?v={vt[0]}"
    ups = []
    for c in [a.get("upc"), a.get("gtin")] + codes_in(desc):
        c = normalize_gtin(str(c or ""))
        if c and c not in ups: ups.append(c)
    price = ((a.get("price") or {}).get("without_tax") or {}).get("value")
    rrp = ((a.get("price") or {}).get("rrp_without_tax") or {}).get("value")
    crumbs = [text(c) for c in re.findall(r'<li class="breadcrumb ">\s*<a [^>]*class="breadcrumb-label link">(.*?)</a>', page, re.S)][1:]
    return dict(store=D, url=url, name=name, brand=canonical_brand(brand), sku=(a.get("sku") or a.get("mpn") or "").strip(),
                upcs=ups, price=f"{price:.2f}" if isinstance(price, (int, float)) and price > 0 else "",
                compare_at=f"{rrp:.2f}" if isinstance(rrp, (int, float)) and rrp else "", currency="USD",
                category=" > ".join(crumbs), shots=shots_of(name, desc), duration=duration_of(desc), description=desc[:600],
                video=vid, image=g(r'<meta property="og:image" content="([^"]+)"', page))

def main(limit=None):
    fetch = PoliteFetcher(delay=1.2, timeout=60, cache_dir=CACHE)
    urls, pg = [], 1
    while True:
        try: sm = fetch(f"https://{D}/xmlsitemap.php?type=products&page={pg}")
        except Blocked: raise
        except Exception as e: print("sitemap page", pg, e); break
        locs = [html.unescape(l) for l in re.findall(r"<url>\s*<loc>\s*([^<\s]+)", sm)]
        urls += locs
        if not locs or pg > 20: break
        pg += 1
    urls = list(dict.fromkeys(urls))[:limit]
    print(len(urls), "product URLs", flush=True)
    rows = []
    for i, u in enumerate(urls, 1):
        if not fetch.allowed(u): print("robots skip", u); continue
        try: page = fetch(u)
        except Blocked as e: print("BLOCKED", e); break
        except Exception as e: print("ERR", u, e); continue
        r = parse(u, page)
        if r and not SKIP_TITLE.search(r["name"]): rows.append(r)
        if i % 200 == 0: print(i, len(rows), flush=True)
    count = collections.Counter(r["video"] for r in rows if r["video"])
    with open(OUT, "w") as fh:
        for r in rows:
            if r["video"] and count[r["video"]] > 2: r["video"] = ""
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"DONE {D}: {len(rows)} rows")

if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else None)
