"""Send the private master file into the admin page's Inventory (Supabase pf_inventory, via pf-inventory-import).

The master file carries prices and supplier costs, so it never enters the repository; this script only moves it
from $PF_CRAWL_DIR to the private table. Nothing is sent without --send, and rows are never removed unless
--prune is also given (prune deletes the untouched rows of this pipeline, batches named "master-...", that this batch
didn't bring, 1,000 a call; other pipelines' rows are never touched. Only use it with a complete master that includes
the supplier price lists).

  PF_INVENTORY_URL=https://<project>.supabase.co/functions/v1/pf-inventory-import
  PF_INVENTORY_TOKEN=<import token>          # its sha256 is stored in pf_secrets 'inventory_import'
  python3 push_inventory.py                  # dry run: counts and a sample row
  python3 push_inventory.py --send           # add new products, refresh ones nobody edited
"""
import hashlib, json, os, re, sys, time, urllib.request
from pathlib import Path

HERE = Path(os.environ.get("PF_CRAWL_DIR", os.path.expanduser("~/.cache/pf-crawl")))
MASTER = Path(os.environ.get("PF_MASTER", HERE / "PF-Fireworks-Master.xlsx"))

def money(v):
    try:
        x = float(str(v).replace("$", "").replace(",", ""))
        return round(x, 2) if 0 < x < 100000 else None
    except Exception:
        return None

def whole(v):
    try: return int(float(v))
    except Exception: return None

def key_of(brand, name, item):
    """A product's identity: brand + item number when it has one, else brand + name (letters and digits only)."""
    norm = lambda s: re.sub(r"[^a-z0-9]", "", (s or "").lower())
    basis = f"{norm(brand)}|{norm(item.split(',')[0])}" if item else f"{norm(brand)}|{norm(name)}"
    return "m-" + hashlib.sha1(basis.encode()).hexdigest()[:20]

def rows():
    import openpyxl
    ws = openpyxl.load_workbook(MASTER, read_only=True)["All products"]
    it = ws.iter_rows(values_only=True)
    head = [str(h) for h in next(it)]
    seen = set()
    for values in it:
        r = dict(zip(head, values))
        name = str(r.get("Product") or "").strip()[:300]
        if not name: continue
        brand, item = str(r.get("Brand") or ""), str(r.get("Item number") or "")
        key = key_of(brand, name, item)
        if key in seen: continue
        seen.add(key)
        codes = [c.strip() for c in str(r.get("Barcodes") or "").split(",") if c.strip()]
        yield {"key": key, "brand": brand, "name": name, "category": str(r.get("Category") or ""),
               "item_number": item, "barcode": codes[0] if codes else "", "more_barcodes": ", ".join(codes[1:]),
               "store_skus": str(r.get("Store SKUs") or ""), "shots": whole(r.get("Shots")),
               "duration": str(r.get("Duration") or ""), "price_list": str(r.get("Supplier price (your price lists)") or ""),
               "wholesale_case": money(r.get("Case price online (low)")),
               "shelf_low": money(r.get("Shelf price (low)")), "shelf_median": money(r.get("Shelf price (median)")),
               "shelf_high": money(r.get("Shelf price (high)")), "demo_video": str(r.get("Demo video") or ""),
               "more_videos": str(r.get("More videos") or ""), "possible_video": str(r.get("Possible video (check)") or ""),
               "product_page": str(r.get("Product page") or ""), "image": str(r.get("Image") or ""),
               "stores_selling": whole(r.get("Stores selling it")), "prices_by_store": str(r.get("Prices by store") or "")[:4000],
               "sources": str(r.get("Sources") or ""), "description": str(r.get("Description") or "")[:2000]}

def post(url, token, body):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"content-type": "application/json", "x-import-token": token})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read())

def main():
    data = list(rows())
    print(f"{len(data)} products in {MASTER.name}; {sum(1 for r in data if r['barcode'])} with a barcode, "
          f"{sum(1 for r in data if r['shelf_median'])} with a shelf price, {sum(1 for r in data if r['wholesale_case'])} with a case price")
    if "--send" not in sys.argv:
        print("dry run (add --send to import); sample:", json.dumps(data[0])[:400]); return
    url, token = os.environ["PF_INVENTORY_URL"], os.environ["PF_INVENTORY_TOKEN"]
    batch = time.strftime("master-%Y%m%d-%H%M%S")
    for i in range(0, len(data), 1000):
        print(i, post(url, token, {"rows": data[i:i + 1000], "batch": batch}), flush=True)
    if "--prune" in sys.argv:  # the server removes at most 1,000 stale rows a call: repeat until none are left
        while True:
            res = post(url, token, {"prune": batch})
            print("prune:", res)
            if not res.get("pruned"): break

if __name__ == "__main__":
    main()
