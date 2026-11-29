"""www.aahfireworks.com (AAH Fireworks, online retail + wholesale). Product pages /<slug>.html from the sitemap:
name (h1), brand ('by <Brand> sold at' in og:title), price (first span.price), SKU as printed, description, YouTube demo.
Videos seen on more than 3 pages are dropped. Writes out/www.aahfireworks.com.jsonl"""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import collections, html, json, re, sys
WORK = _WORK
sys.path.insert(0, _DRIVE_BUILDER); sys.path.insert(0, WORK)
from pf_builder.sources import PoliteFetcher, Blocked, youtube_ids, canonical_brand
from crawl import row, text, shots_of, duration_of, codes_in, SKIP_TITLE

def meta(p, k):
    m = re.search(r'(?is)<meta[^>]+(?:property|name)="%s"[^>]+content="([^"]*)"' % re.escape(k), p)
    return html.unescape(m.group(1)).strip() if m else ""

def main():
    fetch = PoliteFetcher(delay=1.2, timeout=40, cache_dir=WORK + "/cache")
    urls = [u for u in re.findall(r"<loc>\s*([^<\s]+)", fetch("https://www.aahfireworks.com/sitemap.xml"))
            if re.search(r"aahfireworks\.com/[^/]+\.html$", u)]
    print(len(urls), "product URLs", flush=True)
    rows = []
    for i, u in enumerate(urls, 1):
        if not fetch.allowed(u): continue
        try: p = fetch(u)
        except Blocked: raise
        except Exception as e: print(" ", u, e, flush=True); continue
        name = text((re.search(r"(?is)<h1[^>]*>(.*?)</h1>", p) or [0, ""])[1])
        if not name or SKIP_TITLE.search(name): continue
        og = meta(p, "og:title")
        brand = (re.search(r"\bby (.+?) sold at AAH", og) or [0, ""])[1]
        price = (re.search(r'(?is)<div class="product-price">.*?<span class="price">\s*\$([\d,]+\.\d\d)', p) or [0, ""])[1].replace(",", "")
        sku = text((re.search(r"(?is)<td>\s*SKU:\s*</td>\s*<td>(.*?)</td>", p) or [0, ""])[1])
        dm = re.search(r'(?is)<div[^>]+class="[^"]*(?:short-description|description|std)[^"]*"[^>]*>(.*?)</div>', p)
        desc = text(dm.group(1)) if dm else meta(p, "description")
        rows.append(row(store="www.aahfireworks.com", url=u, name=name, brand=canonical_brand(brand), sku=sku, upcs=codes_in(desc),
                        price=price, compare_at="", currency="USD", category="", shots=shots_of(name, desc),
                        duration=duration_of(desc), description=desc[:600], video="", image=meta(p, "og:image"),
                        _yt=list(dict.fromkeys(youtube_ids(p)))))
        if i % 100 == 0: print(f"  {i}/{len(urls)}, {len(rows)} rows", flush=True)
    return rows

if __name__ == "__main__":
    rows, st = [], "DONE"
    try: rows = main()
    except Blocked as e: st = f"BLOCKED ({e})"
    yc = collections.Counter(y for r in rows for y in r["_yt"])
    with open(f"{WORK}/out/www.aahfireworks.com.jsonl", "w") as fh:
        for r in rows:
            own = [y for y in r.pop("_yt") if yc[y] <= 3]
            if len(own) == 1: r["video"] = f"https://www.youtube.com/watch?v={own[0]}"
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"{st} www.aahfireworks.com: {len(rows)} rows", flush=True)
