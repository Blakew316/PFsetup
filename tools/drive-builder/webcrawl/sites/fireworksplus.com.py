"""Fireworks Plus (Magento 2) catalogue -> out/fireworksplus.com.jsonl

Product pages are every sitemap URL whose page has Magento's "product attribute sku" block.
Fields: itemprop=name title, product:price:amount meta, itemprop=sku, the "More Information"
attribute table (Brand, Category, Shot Count, Firing Angle), the description block, the first
gallery "full" image, and a YouTube demo embedded in the description (kept only when the page
has exactly one embed). No barcodes are published. "Wholesale Fireworks - ... Case N/1" pages are
case-pack listings of the same item; they are kept and flagged wholesale_case=true.
The store SKU is kept in store_sku; sku is set only when it looks like a maker item code
(letters+digits, not a descriptive phrase).
Usage: python3 sites/fireworksplus.com.py
"""
import os as _os
_WORK = _os.environ.get("PF_CRAWL_DIR", _os.path.expanduser("~/.cache/pf-crawl"))
_HERE_PARENT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # webcrawl/
_DRIVE_BUILDER = _os.path.dirname(_HERE_PARENT)
import html, json, re, sys
WORK = _WORK
sys.path.insert(0, _DRIVE_BUILDER); sys.path.insert(0, WORK)
from pf_builder.sources import PoliteFetcher, Blocked, normalize_gtin, youtube_ids, canonical_brand
from crawl import text, shots_of, duration_of, codes_in, SKIP_TITLE

DOMAIN = "fireworksplus.com"
BASE = "https://" + DOMAIN
NOT_FW_CAT = re.compile(r"(?i)equipment|casing|beanie|shirt|fuse|igniter|rack|firing system|apparel|lighter|punk")


def log(m): print(m, flush=True)


def sitemap(fetch):
    robots = fetch(BASE + "/robots.txt")
    todo = re.findall(r"(?im)^sitemap:\s*(\S+)", robots) or [BASE + "/sitemap.xml"]
    urls, seen = [], set()
    while todo:
        sm = todo.pop()
        if sm in seen: continue
        seen.add(sm)
        body = fetch(sm)
        for loc in re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", body):
            loc = html.unescape(loc)
            if "<sitemapindex" in body: todo.append(loc)
            else: urls.append(loc)
    return list(dict.fromkeys(urls))


def attr_table(page):
    out = {}
    for k, v in re.findall(r'(?s)<th class="col label" scope="row">([^<]*)</th>\s*<td class="col data"[^>]*>(.*?)</td>', page):
        out[html.unescape(k).strip()] = text(v)
    return out


def looks_like_item_code(s):
    return bool(re.fullmatch(r"[A-Z0-9][A-Z0-9\-\.]{1,24}", s or "")) and bool(re.search(r"\d", s)) and bool(re.search(r"[A-Z]", s))


def parse(url, page):
    if "product attribute sku" not in page: return None
    name = re.search(r'page-title-wrapper" itemprop="name">([^<]*)<', page)
    name = html.unescape(name.group(1)).strip() if name else ""
    sku = re.search(r'itemprop="sku">([^<]*)<', page)
    sku = html.unescape(sku.group(1)).strip() if sku else ""
    price = re.search(r'<meta property="product:price:amount" content="([^"]*)"', page)
    price = price.group(1) if price else ""
    a = attr_table(page)
    dm = re.search(r'(?s)product attribute description">\s*<div class="value"\s*>(.*?)</div>\s*</div>\s*</div>\s*(?:</div>|<div class="product)', page) \
        or re.search(r'(?s)product attribute description">(.*?)additional-attributes', page)
    desc_html = dm.group(1) if dm else ""
    desc = text(desc_html)
    # videos: embeds anywhere in the product main column / description (related-product widgets carry none)
    yt = list(dict.fromkeys(re.findall(r'youtube(?:-nocookie)?\.com/embed/([\w-]{11})', page)))
    vid = f"https://www.youtube.com/watch?v={yt[0]}" if len(yt) == 1 else ""
    if not vid:
        mv = re.search(r'"videoUrl":"([^"]+)"', page)
        vid = mv.group(1).replace("\\/", "/") if mv else ""
    img = re.search(r'"full":"([^"]+)"', page)
    img = img.group(1).replace("\\/", "/") if img else ""
    ups = codes_in(desc)
    old = re.search(r'(?s)class="old-price".*?data-price-amount="([^"]+)"', page[:page.find("product-add-form")] if "product-add-form" in page else "")
    if sku and re.search(r"(?i)-(c|bin)$", sku): code = re.sub(r"(?i)-(c|bin)$", "", sku)  # case / bin pack of the same item
    else: code = sku
    case = bool(re.match(r"(?i)wholesale fireworks\s*-", name)) or "/wholesale-fireworks-" in url
    return dict(store=DOMAIN, url=url, name=name, brand=canonical_brand(a.get("Brand", "")),
                sku=code if looks_like_item_code(code) else "", store_sku=sku, upcs=ups, price=price,
                compare_at=(old.group(1) if old and old.group(1) != price else ""), currency="USD",
                category=a.get("Category", ""), shots=(re.search(r"\d+", a.get("Shot Count", "")) or [""])[0] or shots_of(name, desc),
                duration=duration_of(desc), description=desc[:600], video=vid, image=img,
                firing_angle=a.get("Firing Angle", ""), wholesale_case=case)


def main():
    fetch = PoliteFetcher(delay=1.2, timeout=30, cache_dir=WORK + "/cache")
    urls = sitemap(fetch)
    log(f"{len(urls)} sitemap URLs")
    rows, skipped = [], 0
    for i, u in enumerate(urls, 1):
        if re.search(r"\.(jpg|png|pdf|webp)$", u, re.I) or not fetch.allowed(u): continue
        try: page = fetch(u)
        except Blocked: raise
        except Exception as e: log(f"  {u}: {e}"); continue
        r = parse(u, page)
        if r and r["name"]:
            if SKIP_TITLE.search(r["name"]) or NOT_FW_CAT.search(r["category"]) or NOT_FW_CAT.search(r["name"]): skipped += 1
            else: rows.append(r)
        if i % 200 == 0: log(f"  {i}/{len(urls)} pages, {len(rows)} rows")
    with open(f"{WORK}/out/{DOMAIN}.jsonl", "w") as f:
        for r in rows: f.write(json.dumps(r) + "\n")
    log(f"DONE {DOMAIN}: {len(rows)} rows ({skipped} non-firework items skipped), {sum(bool(r['sku']) for r in rows)} sku, "
        f"{sum(bool(r['price']) for r in rows)} price, {sum(bool(r['video']) for r in rows)} video")


if __name__ == "__main__":
    main()
