"""Red Lantern Fireworks (Liuyang exporter, Nuxt.js B2B shop) -> out/www.redlanternfireworks.com.jsonl

NOT EXTRACTABLE from this environment:
- The 7,326 sitemap product URLs (/product/post/index?typeId=..&oid=..) are server-rendered as empty
  templates ("Price: $0-0", "Shots: 0", empty <title>); every value is filled in by the browser from a
  JSON API: POST https://www.redlanternfireworks.com:8443/ucapi/NdUnauthorized/GetGoodsDetail
  (body {"Oid": <oid>, "BigCategoryId": .., ...}); listings via .../NdUnauthorized/SearchGoods.
- That API host is on port 8443, which this sandbox's outbound proxy does not carry (TLS handshake is
  reset); PoliteFetcher is also GET-only. Prices are additionally hidden until sign-in ("Sign in for
  more details and products"), and the products are export (CE / 1.4G) items without US retail barcodes.
This script re-checks the cached page shells and writes an empty file; it reports what it found.
Usage: python3 sites/www.redlanternfireworks.com.py
"""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import hashlib, html, os, re, sys
WORK = _WORK
CACHE = WORK + "/cache"
DOMAIN = "www.redlanternfireworks.com"


def cached(url):
    p = os.path.join(CACHE, hashlib.sha256(url.encode()).hexdigest()[:32] + ".txt")
    return open(p, encoding="utf-8").read() if os.path.exists(p) else None


def main():
    sm = cached(f"https://{DOMAIN}/sitemap.xml") or ""
    urls = [html.unescape(u) for u in re.findall(r"<loc>\s*([^<]+?)\s*</loc>", sm) if "/product/post/" in u]
    shells = filled = 0
    for u in urls:
        p = cached(u)
        if p is None: continue
        title = re.search(r"(?s)<title>(.*?)</title>", p)
        if title and title.group(1).strip(): filled += 1
        else: shells += 1
    open(f"{WORK}/out/{DOMAIN}.jsonl", "w").close()
    print(f"DONE {DOMAIN}: {len(urls)} product URLs; cached pages: {shells} empty shells, {filled} with content; 0 rows "
          f"(data only via the :8443 JSON API, unreachable here)")


if __name__ == "__main__":
    main()
