"""Re-read saved product pages for barcodes the first readers missed. No new requests.

Writes enrich.jsonl: {"url": ..., "upcs": [...]} for pages that show exactly one or two valid codes
labelled as UPC/GTIN/EAN/barcode (text, data attributes, page data or schema.org metadata).
"""
import glob, hashlib, json, os, re, sys
from multiprocessing import Pool
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))
from pf_builder.sources import normalize_gtin

LABELLED = [
    re.compile(r'(?i)"(?:gtin\d{0,2}|upc|upc_?code|barcode|ean\d{0,2})"\s*:\s*"?(\d[\d\s-]{6,17}\d)'),
    re.compile(r'(?i)data-(?:product-)?(?:upc|gtin|barcode|ean)\s*=\s*"(\d[\d\s-]{6,17}\d)"'),
    re.compile(r'(?i)itemprop="gtin\d{0,2}"[^>]*content="(\d{8,14})"'),
    re.compile(r'(?i)\b(?:upc|gtin|ean|bar\s?code)\b(?:\s*(?:code|#|no\.?|number))?\s*(?:</?[a-z][^>]{0,80}>\s*){0,4}[:#]?\s*(?:</?[a-z][^>]{0,80}>\s*){0,4}(\d[\d \-]{6,17}\d)'),
]
STRIP = re.compile(r'(?is)<(script[^>]*type="application/ld\+json"[^>]*|nav|footer|header)[^>]*>.*?</\1>')
RELATED = re.compile(r'(?is)(related|recommended|you may also like|recently viewed|upsell|cross-sell)')

def codes_in(page):
    # drop blocks that describe other products before looking
    body = re.split(r'(?i)<(?:section|div)[^>]+(?:related|recommend|upsell|recently)', page, maxsplit=1)[0]
    found = []
    for rx in LABELLED:
        for m in rx.finditer(body):
            c = normalize_gtin(re.sub(r"[\s-]", "", m.group(1)))
            if c and c not in found: found.append(c)
    return found

def work(row):
    url, have = row
    path = "cache/" + hashlib.sha256(url.encode()).hexdigest()[:32] + ".txt"
    if not os.path.exists(path): return None
    try: page = open(path, encoding="utf-8", errors="replace").read()
    except Exception: return None
    found = [c for c in codes_in(page) if c not in have]
    if not found or len(found) + len(have) > 2: return None
    return {"url": url, "upcs": found}

if __name__ == "__main__":
    rows = [json.loads(l) for f in glob.glob("out/*.jsonl") for l in open(f)]
    todo = list({r["url"]: tuple(r.get("upcs") or []) for r in rows if r.get("url", "").startswith("http")}.items())
    print(len(todo), "pages to re-read", flush=True)
    n = 0
    with Pool(8) as pool, open("enrich.jsonl", "w") as out:
        for i, res in enumerate(pool.imap_unordered(work, todo, chunksize=64), 1):
            if res:
                out.write(json.dumps(res) + "\n"); n += 1
            if i % 10000 == 0: print(f"  {i} read, {n} pages with new barcodes", flush=True)
    print("DONE", n, "pages with new barcodes", flush=True)
