"""Rich catalogue crawl for the master file: one JSONL row per product.

Usage: crawl.py shopify|woo|sitemap <domain> <out.jsonl> [max_pages]
Uses pf_builder's PoliteFetcher: honest UA, robots.txt, >=1.2s per host, stops on any refusal.
"""
import html, json, re, sys, urllib.parse, gzip
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))
from pf_builder.sources import (PoliteFetcher, Blocked, normalize_gtin, youtube_ids, shopify_product_list,
                                shopify_details, woo_product_list, canonical_brand, _NOT_FIREWORKS)

import os
WORK = os.environ.get("PF_CRAWL_DIR", os.path.expanduser("~/.cache/pf-crawl"))
CACHE = os.path.join(WORK, "cache")
SKIP_TITLE = re.compile(r"(?i)gift ?card|e-gift|\bt-?shirt|hoodie|\bhat\b|tumbler|koozie|\blighters?\b|\bpunks?\b|banner|\bsign\b|"
                        r"\bbundle\b| \+ |\bcombo\b|membership|donation|shipping|deposit|launch(ing)? (tube|rack)|"
                        r"\bmortar rack|\brack\b|\bfuses?\b|igniter|firing system|ticket")
# Never fireworks, whatever else the name says.
MERCH = re.compile(r"(?i)gift ?card|e-gift|\bt-?shirt|hoodie|tumbler|koozie|membership|donation|shipping|deposit")
STRONG_GEAR = re.compile(r"(?i)replacement tubes?|\b(shell|mortar|tube|launch(ing)?|shooter)s?\b.*\bracks?\b|"
                         r"\b(fan|display)\s+racks?\b|\bracks?\b.*\b(shell|mortar|tube)s?\b|\bracks? \(single\)|"
                         r"^\W*((black|yellow|red|blue|green|orange|white|silver|gold)\W*)?\d+\W*shots?\W*racks?\b|"
                         r"\b(safety|visco|quick|slow|cannon|canon|time|artillery) ?fuses?\b|\bfuses?\s*(\(|$)|\bfusee|"
                         r"\d+\s*(sec|second)s?\s*/\s*(ft|foot)|\b\d+\s*(hr|hour|min|minute)s?\.?\s*punks?\b|"
                         r"^\W*(rocket\s+)?launch(ing)?\s+tubes?\W*$|firing system|igniter")
GEAR_WORD = re.compile(r"(?i)\bfuses?\b|\bpunks?\b|\bracks?\b|\blighters?\b")
# A name or a shop's product type that names a firework outranks the other words: "High Lighter 8-Shot Standard
# Aerial Cake", "M-1000 Single Fuse Firecracker", "MAGA Hat Fountain"; "Ticket To Ride" filed under Cakes.
FIREWORK_KIND = re.compile(r"(?i)\b(multi-?shots?|\d+\s*-?\s*shots?|cakes?|\d+\s*g(rams?)?|sparklers?|firecrackers?|fountains?|(roman )?candles?|"
                           r"rockets?|artillery|shells?|repeaters?|novelt(y|ies)|smokes?|assortments?|aerials?|missiles?|"
                           r"spinners?|parachutes?|snaps?|poppers?|snakes?|ground)\b")
GEAR_KIND = re.compile(r"(?i)\bracks?\b|\bfuses?\b|suppl|equipment|merch|igniter|\bfiring\b|\btubes?\b|\bmortars?\b|\bpro\b|"
                       r"apparel|banner|\bflags?\b|lighter|\bpunks?\b|\bgift|accessor")


def skip_title(title, kind=""):
    """Whether a listing is gear, merchandise or a fee rather than a firework, from its name and the shop's type for it.

    Merchandise and unmistakable gear ("Safety Fuse (12 ft)", "2 Hour Punks", "Shot Rack Replacement Tubes") always
    go; a name that says what firework it is stays; a lone gear word (fuse, punk, rack, lighter) goes; any other
    word ("Ticket To Ride", "Pyro Bundle", "Combo Pack") goes unless the shop files the item under a firework type."""
    t = title or ""
    if MERCH.search(t) or STRONG_GEAR.search(t): return True
    if not SKIP_TITLE.search(t): return False
    if FIREWORK_KIND.search(t): return False
    if GEAR_WORD.search(t): return True
    return not (FIREWORK_KIND.search(kind or "") and not GEAR_KIND.search(kind or ""))

def text(s):
    s = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", s or "")
    s = re.sub(r"(?s)<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", html.unescape(s)).strip()

def shots_of(*parts):
    for p in parts:
        m = re.search(r"(?i)(\d{1,4})\s*[- ]?(?:shots?|shot|rounds?)\b", p or "")
        if m: return m.group(1)
    return ""

def duration_of(*parts):
    for p in parts:
        m = re.search(r"(?i)(?:duration|run ?time|time)\s*[:\-]?\s*(\d{1,3}(?::\d\d)?)\s*(s|sec|seconds|min|minutes)?", p or "")
        if m: return m.group(1) + (" " + m.group(2) if m.group(2) else "")
        m = re.search(r"(?i)(\d{1,3})\s*(seconds|secs?)\b", p or "")
        if m: return m.group(1) + " sec"
    return ""

def codes_in(t):
    """UPC/EAN printed in page text next to a label."""
    out = []
    for m in re.finditer(r"(?i)\b(?:upc|barcode|gtin|ean)\s*(?:code|#|no\.?|number)?\s*[:#]?\s*([0-9][0-9 \-]{10,18}[0-9])", t or ""):
        c = normalize_gtin(re.sub(r"[ \-]", "", m.group(1)))
        if c and c not in out: out.append(c)
    return out

def sku_in(t):
    m = re.search(r"(?i)\b(?:item\s*(?:#|no\.?|number)|sku|product\s*(?:#|code))\s*[:#]?\s*([A-Z0-9][A-Z0-9\-]{2,19})\b", t or "")
    return m.group(1).upper() if m and re.search(r"\d", m.group(1)) else ""

def wistia_or_vimeo(page):
    m = re.search(r"https?://(?:[\w-]+\.)?wistia\.(?:com|net)/(?:medias|embed/iframe)/(\w{8,12})", page or "")
    if m: return f"https://fast.wistia.net/embed/iframe/{m.group(1)}"
    m = re.search(r"player\.vimeo\.com/video/(\d+)|vimeo\.com/(\d{6,})", page or "")
    if m: return f"https://vimeo.com/{m.group(1) or m.group(2)}"
    m = re.search(r'https?://[^"\'\s>]+\.mp4', page or "")
    return m.group(0) if m else ""

def ld_products(page):
    found = []
    for blob in re.findall(r'(?is)<script[^>]+application/ld\+json[^>]*>(.*?)</script>', page or ""):
        try: data = json.loads(blob.strip())
        except Exception: continue
        stack = [data]
        while stack:
            d = stack.pop()
            if isinstance(d, list): stack += d; continue
            if not isinstance(d, dict): continue
            if "@graph" in d: stack += d["@graph"] if isinstance(d["@graph"], list) else [d["@graph"]]
            t = d.get("@type"); t = t if isinstance(t, list) else [t]
            if "Product" in t or "ProductGroup" in t: found.append(d)
            if "hasVariant" in d: stack += d["hasVariant"] if isinstance(d["hasVariant"], list) else [d["hasVariant"]]
    return found

def offer_price(d):
    offers = d.get("offers"); offers = offers if isinstance(offers, list) else [offers]
    for o in offers:
        if isinstance(o, dict):
            p = o.get("price") or o.get("lowPrice") or (o.get("priceSpecification") or {}).get("price") if isinstance(o.get("priceSpecification"), dict) else o.get("price") or o.get("lowPrice")
            if p not in (None, ""): return str(p), o.get("priceCurrency", "USD")
    return "", ""

def row(**k):
    k.setdefault("upcs", [])
    img = k.get("image")
    if isinstance(img, list): img = img[0] if img else ""
    if isinstance(img, dict): img = img.get("contentUrl") or img.get("url") or ""
    k["image"] = img or ""
    return k

def crawl_shopify(domain, out, fetch, log):
    base = "https://" + domain
    products = shopify_product_list(base, fetch)
    log(f"{domain}: {len(products)} listed")
    for i, p in enumerate(products, 1):
        title = p.get("title") or ""
        if skip_title(title, p.get("product_type") or "") or _NOT_FIREWORKS.search(p.get("product_type") or ""): continue
        try: p = {**p, **shopify_details(base, p["handle"], fetch)}
        except Blocked: raise
        except Exception as e: log(f"  detail {p.get('handle')}: {e}")
        vs = p.get("variants") or []
        body = p.get("body_html") or ""
        desc = text(body)
        ups = []
        for v in vs:
            c = normalize_gtin(v.get("barcode") or "")
            if c and c not in ups: ups.append(c)
        ups += [c for c in codes_in(desc) if c not in ups]
        yt = youtube_ids(body)
        price = next((v.get("price") for v in vs if v.get("price")), "")
        compare = next((v.get("compare_at_price") for v in vs if v.get("compare_at_price")), "")
        tags = p.get("tags"); tags = tags if isinstance(tags, str) else ", ".join(tags or [])
        out(row(store=domain, url=f"{base}/products/{p['handle']}", name=title, brand=canonical_brand(p.get("vendor") or ""),
                sku=(vs[0].get("sku") or "").strip() if vs else "", upcs=ups, price=price, compare_at=compare or "", currency="USD",
                category=p.get("product_type") or "", shots=shots_of(title, desc, tags), duration=duration_of(desc, tags),
                description=desc[:600], video=(f"https://www.youtube.com/watch?v={yt[0]}" if len(set(yt)) == 1 else "") or wistia_or_vimeo(body),
                image=((p.get("images") or [{}])[0] or {}).get("src", ""), variants=len(vs)))
        if i % 100 == 0: log(f"  {domain}: {i}/{len(products)}")

def crawl_woo(domain, out, fetch, log):
    base = "https://" + domain
    products = woo_product_list(base, fetch)
    log(f"{domain}: {len(products)} listed")
    for i, p in enumerate(products, 1):
        name = html.unescape(p.get("name") or "")
        cats = [html.unescape(c.get("name", "")) for c in p.get("categories") or []]
        if skip_title(name, ", ".join(cats)) or (cats and all(_NOT_FIREWORKS.search(c) for c in cats)): continue
        pr = p.get("prices") or {}
        minor = int(pr.get("currency_minor_unit") or 2)
        price = f"{int(pr['price']) / 10**minor:.2f}" if str(pr.get("price") or "").isdigit() and int(pr["price"]) > 0 else ""
        reg = f"{int(pr['regular_price']) / 10**minor:.2f}" if str(pr.get("regular_price") or "").isdigit() and int(pr["regular_price"]) > 0 else ""
        desc = text((p.get("description") or "") + " " + (p.get("short_description") or ""))
        ups = []
        for a in p.get("attributes") or []:
            if re.search(r"(?i)upc|barcode|gtin|ean", a.get("name", "")):
                ups += [c for c in (normalize_gtin(t.get("name", "")) for t in a.get("terms") or []) if c]
        attrs = " ".join(f"{a.get('name')}: {', '.join(t.get('name','') for t in a.get('terms') or [])}" for a in p.get("attributes") or [])
        page, video = "", ""
        if p.get("permalink"):
            try:
                page = fetch(p["permalink"])
            except Blocked: raise
            except Exception as e: log(f"  page {p['permalink']}: {e}")
        main = page
        for d in ld_products(page):
            for k in ("gtin12", "gtin13", "gtin14", "gtin", "gtin8"):
                c = normalize_gtin(str(d.get(k) or ""))
                if c and c not in ups: ups.append(c)
        ups += [c for c in codes_in(text(main)) + codes_in(desc) if c not in ups]
        yt = list(dict.fromkeys(youtube_ids(main)))
        video = (f"https://www.youtube.com/watch?v={yt[0]}" if len(yt) == 1 else "") or wistia_or_vimeo(main if not yt else "")
        out(row(store=domain, url=p.get("permalink", ""), name=name, brand="", sku=(p.get("sku") or "").strip(), upcs=ups,
                price=price, compare_at=reg if reg != price else "", currency=pr.get("currency_code", "USD"),
                category=", ".join(cats), shots=shots_of(name, attrs, desc), duration=duration_of(attrs, desc),
                description=desc[:600], video=video, image=((p.get("images") or [{}])[0] or {}).get("src", ""),
                attrs=attrs[:300], videos_on_page=len(yt)))
        if i % 100 == 0: log(f"  {domain}: {i}/{len(products)}")

PRODUCTISH = re.compile(r"(?i)/(products?|fireworks?|item|shop|catalog|portfolio-items?|consumer|collections/[^/]+/products)/[^/?#]+/?$")

def sitemap_urls(domain, fetch, log, limit=20000):
    base = "https://" + domain
    robots = fetch(base + "/robots.txt")
    todo = [urllib.parse.urljoin(base, s) for s in re.findall(r"(?im)^sitemap:\s*(\S+)", robots)] or [base + "/sitemap.xml"]
    # Common places when robots.txt names none or the named one is gone: WordPress/Yoast, BigCommerce, Wix/Squarespace
    fallbacks = [base + p for p in ("/sitemap.xml", "/sitemap_index.xml", "/wp-sitemap.xml", "/xmlsitemap.php",
                                    "/product-sitemap.xml", "/sitemap_products_1.xml", "/store-products-sitemap.xml")]
    seen, urls = set(), []
    while (todo or fallbacks) and len(seen) < 300:
        if not todo:
            if urls: break
            todo.append(fallbacks.pop(0))
        sm = todo.pop(0)
        if sm in seen: continue
        seen.add(sm)
        try: body = fetch(sm)
        except Blocked: raise
        except Exception as e: log(f"  sitemap {sm}: {e}"); continue
        locs = [html.unescape(l) for l in re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", body)]
        if "<sitemapindex" in body:
            # product sitemaps first; skip blog/tag/author/page sitemaps
            subs = [l for l in locs if not re.search(r"(?i)post-|blog|tag|author|categor|page-sitemap|news|attachment|users", l)]
            todo += sorted(subs, key=lambda l: 0 if re.search(r"(?i)product|firework|item", l) else 1)
        else:
            urls += locs
    host = urllib.parse.urlsplit(base).netloc.replace("www.", "")
    urls = [u for u in dict.fromkeys(urls) if urllib.parse.urlsplit(u).netloc.replace("www.", "") == host]
    prod = [u for u in urls if PRODUCTISH.search(urllib.parse.urlsplit(u).path)]
    log(f"{domain}: {len(urls)} sitemap URLs, {len(prod)} look like products")
    return (prod or urls)[:limit]

def crawl_sitemap(domain, out, fetch, log, limit=20000):
    for i, url in enumerate(sitemap_urls(domain, fetch, log, limit), 1):
        if re.search(r"\.(jpg|png|pdf|webp)$", url, re.I): continue
        if not fetch.allowed(url): continue  # listed in the sitemap but kept out by robots.txt
        try: page = fetch(url)
        except Blocked: raise
        except Exception as e: log(f"  {url}: {e}"); continue
        lds = ld_products(page)
        title = html.unescape((re.search(r'(?is)<meta[^>]+property="og:title"[^>]+content="([^"]+)"', page) or re.search(r"(?is)<h1[^>]*>(.*?)</h1>", page) or [None, ""])[1])
        main = page
        body = text(re.sub(r"(?is)<(header|footer|nav)[^>]*>.*?</\1>", " ", page))
        yt = list(dict.fromkeys(youtube_ids(main)))
        vid = (f"https://www.youtube.com/watch?v={yt[0]}" if len(yt) == 1 else "") or (wistia_or_vimeo(main) if not yt else "")
        if lds:
            emit_page(domain, url, page, lds, out)
        elif emit_plain(domain, url, page, out):
            pass
        elif PRODUCTISH.search(urllib.parse.urlsplit(url).path) and (yt or codes_in(body) or sku_in(body)):
            out(row(store=domain, url=url, name=text(title), brand="", sku=sku_in(body), upcs=codes_in(body), price="", compare_at="",
                    currency="", category="", shots=shots_of(title, body[:3000]), duration=duration_of(body[:4000]),
                    description=body[:400], video=vid, image=""))
        if i % 100 == 0: log(f"  {domain}: {i} pages")

def emit_page(domain, url, page, lds, out):
        title = html.unescape((re.search(r'(?is)<meta[^>]+property="og:title"[^>]+content="([^"]+)"', page) or re.search(r"(?is)<h1[^>]*>(.*?)</h1>", page) or [None, ""])[1])
        main = page
        body = text(re.sub(r"(?is)<(header|footer|nav)[^>]*>.*?</\1>", " ", page))
        yt = list(dict.fromkeys(youtube_ids(main)))
        vid = (f"https://www.youtube.com/watch?v={yt[0]}" if len(yt) == 1 else "") or (wistia_or_vimeo(main) if not yt else "")
        if True:
            for d in lds[:1]:
                ups = []
                for k in ("gtin12", "gtin13", "gtin14", "gtin", "gtin8"):
                    c = normalize_gtin(str(d.get(k) or ""))
                    if c and c not in ups: ups.append(c)
                for v in d.get("hasVariant") or []:
                    if isinstance(v, dict):
                        for k in ("gtin12", "gtin13", "gtin14", "gtin"):
                            c = normalize_gtin(str(v.get(k) or ""))
                            if c and c not in ups: ups.append(c)
                ups += [c for c in codes_in(body) if c not in ups]
                price, cur = offer_price(d)
                b = d.get("brand"); b = b.get("name", "") if isinstance(b, dict) else (b or "")
                desc = text(str(d.get("description") or ""))
                vids = d.get("video"); vids = vids if isinstance(vids, list) else [vids]
                for v in vids:
                    if isinstance(v, dict) and not vid:
                        vid = v.get("embedUrl") or v.get("contentUrl") or ""
                out(row(store=domain, url=url, name=html.unescape(str(d.get("name") or title)), brand=canonical_brand(str(b)),
                        sku=str(d.get("sku") or d.get("mpn") or "") or sku_in(body), upcs=ups, price=price, compare_at="", currency=cur,
                        category=str(d.get("category") or ""), shots=shots_of(str(d.get("name")), desc, body[:3000]),
                        duration=duration_of(desc, body[:4000]), description=desc[:600] or body[:400], video=vid,
                        image=d.get("image")))

def first(pattern, page, flags=re.I | re.S):
    m = re.search(pattern, page or "", flags)
    return html.unescape(re.sub(r"(?s)<[^>]+>", " ", m.group(1))).strip() if m else ""

def emit_plain(domain, url, page, out):
    """A product page without JSON-LD (BigCommerce, Magento, NetSuite): microdata and labelled fields."""
    carts = len(re.findall(r"(?i)add[ -]?to[ -]?cart|addtocart|add_to_cart|product-add", page or ""))
    if not carts or carts > 4 or "?" in url: return False  # none: not a shop page; many: a listing
    name = first(r"<h1[^>]*>(.*?)</h1>", page)
    if not name or len(name) > 160: return False
    body = text(re.sub(r"(?is)<(header|footer|nav)[^>]*>.*?</\1>", " ", page))
    sku = (first(r'data-product-sku[^>]*>([^<]{2,30})<', page) or first(r'itemprop="sku"[^>]*content="([^"]+)"', page)
           or first(r'itemprop="sku"[^>]*>([^<]{2,30})<', page) or sku_in(body))
    ups = []
    for raw in re.findall(r'(?i)data-product-upc[^>]*>\s*([0-9 ]{8,16})\s*<|itemprop="gtin\d*"[^>]*content="(\d+)"', page):
        c = normalize_gtin("".join(raw).replace(" ", ""))
        if c and c not in ups: ups.append(c)
    ups += [c for c in codes_in(body) if c not in ups]
    price = (first(r'data-product-price-without-tax[^>]*>\s*\$?([0-9.,]+)', page) or first(r'itemprop="price"[^>]*content="([0-9.]+)"', page)
             or first(r'(?:class|id)="[^"]*(?:price|our-price|sale-price)[^"]*"[^>]*>\s*\$\s*([0-9.,]+)', page))
    if not (sku or ups or price): return False
    yt = list(dict.fromkeys(youtube_ids(page)))
    vid = (f"https://www.youtube.com/watch?v={yt[0]}" if len(yt) == 1 else "") or (wistia_or_vimeo(page) if not yt else "")
    desc = first(r'(?:id|class)="[^"]*(?:productView-description|product-description|tab-description)[^"]*"[^>]*>(.*?)</(?:div|section)>', page)
    if re.search(r"(?i)facebook|instagram", desc) or len(desc) < 25: desc = ""
    out(row(store=domain, url=url, name=name, brand=first(r'(?:productView-brand|itemprop="brand")[^>]*>(?:\s*<[^>]+>)*\s*([^<]{2,40})<', page),
            sku=sku.upper() if re.search(r"\d", sku) else "", upcs=ups, price=price.replace(",", ""), compare_at="", currency="USD",
            category="", shots=shots_of(name, desc, body[:3000]), duration=duration_of(desc, body[:4000]),
            description=text(desc)[:600], video=vid, image=""))
    return True

LINK = re.compile(r'(?i)href="([^"#]+)"')
SKIP_LINK = re.compile(r"(?i)\.(jpg|jpeg|png|gif|webp|svg|pdf|zip|css|js|ico|mp4)(\?|$)|/(cart|checkout|account|login|"
                       r"register|wishlist|compare|search|blog|news|tag|author|feed|wp-admin|customer|sendfriend)\b|"
                       r"[?&](sort|order|dir|limit|mode|filter|price|add-to-cart|orderby|view)=")

def crawl_spider(domain, out, fetch, log, limit=6000):
    """Follow same-site links from the home page; keep pages that describe one product (JSON-LD Product)."""
    base = "https://" + domain
    host = domain.replace("www.", "")
    queue, seen, n = [base + "/"], set(), 0
    while queue and len(seen) < limit:
        url = queue.pop(0)
        if url in seen: continue
        seen.add(url)
        if not fetch.allowed(url): continue  # a page robots.txt keeps out is skipped, not fetched
        try: page = fetch(url)
        except Blocked: raise
        except Exception as e: continue
        lds = ld_products(page)
        if lds:
            emit_page(domain, url, page, lds, out); n += 1
        elif emit_plain(domain, url, page, out):
            n += 1; lds = [1]
        for href in LINK.findall(page):
            u = urllib.parse.urljoin(url, html.unescape(href)).split("#")[0]
            p = urllib.parse.urlsplit(u)
            if p.scheme not in ("http", "https") or p.netloc.replace("www.", "") != host or SKIP_LINK.search(u): continue
            if u not in seen and u not in queue:
                # product-looking and pagination links first
                if re.search(r"(?i)product|firework|item|/p/|page=\d|/page/\d|\.html?$", u): queue.insert(0, u) if lds else queue.append(u)
                else: queue.append(u)
        if len(seen) % 200 == 0: log(f"  {domain}: {len(seen)} pages, {n} products")

if __name__ == "__main__":
    kind, domain, path = sys.argv[1:4]
    limit = int(sys.argv[4]) if len(sys.argv) > 4 else 20000
    fetch = PoliteFetcher(delay=1.2, timeout=30, cache_dir=CACHE)
    n = 0
    with open(path, "w") as fh:
        def out(r):
            global n; n += 1
            fh.write(json.dumps(r, ensure_ascii=False) + "\n"); fh.flush()
        log = lambda m: print(m, flush=True)
        try:
            {"shopify": crawl_shopify, "woo": crawl_woo, "sitemap": lambda d, o, f, l: crawl_sitemap(d, o, f, l, limit),
             "spider": lambda d, o, f, l: crawl_spider(d, o, f, l, limit)}[kind](domain, out, fetch, log)
            print(f"DONE {domain}: {n} rows", flush=True)
        except Blocked as e:
            print(f"BLOCKED {domain} after {n} rows: {e}", flush=True)
        except Exception as e:
            import traceback; traceback.print_exc()
            print(f"FAILED {domain} after {n} rows: {e}", flush=True)
