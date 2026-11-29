"""Springfield Fireworks (WooCommerce): public Store API /wp-json/wc/store/v1/products.
The site sits behind SiteGround's bot check ("One moment, please..."): it served Store API pages 1-2, then the check
(page 2 in the first run, sitemap_index.xml in this one). Per the rules the site is stopped there: MAX_PAGES = 2 and
no product pages are fetched. Rows come from the API JSON only (price, SKU, brand, YouTube in the description)."""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import html, json, re, sys
sys.path.insert(0, _DRIVE_BUILDER)
sys.path.insert(0, _HERE_PARENT)
from pf_builder.sources import PoliteFetcher, Blocked, normalize_gtin, youtube_ids, canonical_brand, _NOT_FIREWORKS
from crawl import text, shots_of, duration_of, codes_in, wistia_or_vimeo, SKIP_TITLE, CACHE

D = "springfieldfireworks.com"
OUT = f"{_WORK}/out/{D}.jsonl"
MAX_PAGES = 2
BOT = re.compile(r"(?i)<title>\s*One moment, please|sgcaptcha")

def money(v, minor):
    return f"{int(v) / 10**minor:.2f}" if str(v or "").isdigit() and int(v) > 0 else ""

def main():
    fetch = PoliteFetcher(delay=1.2, timeout=60, cache_dir=CACHE)
    products = []
    for page in range(1, MAX_PAGES + 1):
        body = fetch(f"https://{D}/wp-json/wc/store/v1/products?per_page=100&page={page}")
        if BOT.search(body[:3000]): print("BOT CHECK on page", page, "- stopping site"); break
        batch = json.loads(body)
        if not batch: break
        products += batch
        if len(batch) < 100: break
    n = 0
    with open(OUT, "w") as fh:
        for p in products:
            name = html.unescape(p.get("name") or "")
            cats = [html.unescape(c.get("name", "")) for c in p.get("categories") or []]
            if SKIP_TITLE.search(name) or (cats and all(_NOT_FIREWORKS.search(c) for c in cats)): continue
            pr = p.get("prices") or {}
            minor = int(pr.get("currency_minor_unit") or 2)
            price, reg = money(pr.get("price"), minor), money(pr.get("regular_price"), minor)
            dh = (p.get("description") or "") + " " + (p.get("short_description") or "")
            desc = text(dh)
            yt = youtube_ids(dh)
            vid = (f"https://www.youtube.com/watch?v={yt[0]}" if len(yt) == 1 else "") or (wistia_or_vimeo(dh) if not yt else "")
            brands = [html.unescape(b.get("name", "")) for b in p.get("brands") or []]
            ups = []
            for a in p.get("attributes") or []:
                if re.search(r"(?i)upc|barcode|gtin|ean", a.get("name", "")):
                    ups += [c for c in (normalize_gtin(t.get("name", "")) for t in a.get("terms") or []) if c]
            ups += [c for c in codes_in(desc) if c not in ups]
            row = dict(store=D, url=p.get("permalink", ""), name=name, brand=canonical_brand(brands[0]) if brands else "",
                       sku=(p.get("sku") or "").strip(), upcs=ups, price=price, compare_at=reg if reg != price else "",
                       currency=pr.get("currency_code", "USD"), category=", ".join(cats), shots=shots_of(name, desc),
                       duration=duration_of(desc), description=desc[:600], video=vid,
                       image=((p.get("images") or [{}])[0] or {}).get("src", ""))
            fh.write(json.dumps(row, ensure_ascii=False) + "\n"); n += 1
    print(f"PARTIAL {D}: {n} rows from {len(products)} API products (stopped at bot check)")

if __name__ == "__main__":
    main()
