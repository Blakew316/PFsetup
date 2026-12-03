"""Staged crawl rows -> product database records (codes, names, brands, demo videos; never prices).

Rules:
* A retail store's own SKU is not printed on the box, so only maker/distributor sites give item numbers.
* A row needs a barcode (or a maker item number) to enter the database; name-only rows go to the master file only.
* A barcode a store puts on more than one product, or a video it embeds on more than 3 products, is dropped.
"""
import os, collections, glob, json, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rows as staged
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))
from pf_builder.productdb import ProductDB, Record
from pf_builder.sources import _clean_shop_name, canonical_brand, normalize_gtin

MAKERS = {"www.fireworks.com": "Phantom Fireworks", "legendfireworks.com": "Legend Fireworks", "foxfireworks.com": "Fox Fireworks",
          "www.redrhinofireworks.com": "Red Rhino Fireworks", "www.worldclassfireworks.com": "World Class Fireworks",
          "www.boomwowfireworks.com": "Boom Wow Fireworks", "madoxfireworks.com": "Mad Ox Fireworks",
          "cuttingedgefireworks.com": "Cutting Edge Fireworks", "skysongfireworks.com": "Skysong Fireworks",
          "www.pandafireworks.com": "Panda Fireworks", "boomerfireworks.com": "Boomer Fireworks", "winda-fireworks.com": "Winda Fireworks",
          "monkeymaniafireworks.com": "Monkey Mania Fireworks", "flashingfireworks.com": "", "dominatorfireworks.com": "Dominator Fireworks",
          "www.tntfireworks.com": "TNT Fireworks", "www.spiritof76.com": "", "wholesale.bigfireworks.com": "Big Fireworks",
          "pyrodemonfireworks.com": "Pyro Demon Fireworks", "www.skybacon.com": "Sky Bacon Fireworks", "bellinofireworks.com": "",
          "fireworkswholesale.com": "Phantom Fireworks", "fareastimporting.com": "", "megabangerfireworks.com": "Megabanger",
          "www.miraclefireworks.net": "Miracle Fireworks"}

# Maker sites whose "SKU" field holds something else (shot counts, internal ids)
UNTRUSTED_SKUS = {"www.pandafireworks.com", "bellinofireworks.com"}

# A maker's own catalogue or item list published as a document (out/doc-*.jsonl): its item numbers are printed on the boxes.
MAKER_DOCS = [("dominatorfireworks.com-", "Dominator Fireworks"), ("redrhinofireworks.com-", "Red Rhino Fireworks"),
              ("cuttingedgefireworks.com-", "Cutting Edge Fireworks"), ("greatgrizzly.com-", "Great Grizzly Fireworks"),
              ("royalpyrotechnie.com-", "Royal Pyrotechnie"), ("sfxfireworks.com-", "SFX Fireworks"),
              ("wwf-2024-catalog-pdf", "Flashing Fireworks"), ("shogunvulcan.com-", "Shogun Fireworks"),
              ("t-skyfireworks-com-", "T-Sky Fireworks"), ("megabangerfireworks-com-", "Megabanger"),
              ("getwinda.com-", "Winda Fireworks"), ("wincofireworks.com-", "Winco Fireworks"), ("wwf-2025-catalog-pdf", "Flashing Fireworks"),
              ("raccoonfireworksusa-com-", "Raccoon Fireworks")]

# Distributor lists that print the maker's own item number beside the brand (DM226 Dominator, TG0167 Top Gun,
# P5179 Winda): the number is trusted only on rows where the list names the brand.
BRANDED_SKU_DOCS = ("rkmfireworks-com-2026-consumer-sheet", "fireworks1-com-2026-pricelist",
                    "squarespace-1.4g-consumer-inventory-2026-02-25-cwm", "flashingthunder.com-2026-catalog-pdf",
                    "kneppysfireworks-com-2026-wholesale-xlsx",
                    "starspanglednovelties-com-2026-stock-report-pdf", "schneitter-2024-winter-1.4g-pricelist",
                    "official-virginia-2026-vdfp", "herbiesfireworks-2026-item-xref",
                    "lewsfireworks-com-2026-barcodes-retail-descriptions",
                    "herbiesfireworks-com-2025-new-items-pdf",
                    "twinfireworks.com-2026-catalog-pdf")
# Lists that aren't consumer products (pro-line articles), or a second reading of a list read by a newer reader.
SKIP_DOCS = ("rkmfireworks-com-2026-articles-pyrotechnic-sheet",)

def maker_of(store):
    return next((b for prefix, b in MAKER_DOCS if store.startswith(prefix)), None)

def load_rows(paths):
    for p in paths:
        for line in open(p):
            try: yield json.loads(line)
            except Exception: pass

def records(rows):
    by_store = collections.defaultdict(list)
    for r in rows: by_store[r["store"]].append(r)
    out = []
    for store, rs in by_store.items():
        if store in SKIP_DOCS: continue
        code_count = collections.Counter(c for r in rs for c in set(r.get("upcs") or []))
        video_count = collections.Counter(r.get("video") for r in rs if r.get("video"))
        maker = store in MAKERS or maker_of(store) is not None
        for r in rs:
            if re.search(r"(?i)pro", str(r.get("fireworks_class") or "")): continue  # pro-line, not consumer
            branded = store in BRANDED_SKU_DOCS and bool(staged.brand(r.get("brand") or ""))
            sku = (r.get("sku") or "").strip().upper() if maker or branded else ""
            if sku and (not re.search(r"\d", sku) or len(sku) > 20): sku = ""
            # item numbers read by OCR count only in the maker's exact pattern
            if sku and store.startswith("megabangerfireworks-com-") and not re.fullmatch(r"MB-\d{3,4}(ABC|[A-C])?", sku): sku = ""
            # shot counts and short shop numbers ("33", "300", "2025") are not item numbers
            if sku and (store in UNTRUSTED_SKUS or (sku.isdigit() and len(sku) < 5) or re.search(r"-00$", sku)): sku = ""
            ups = [c for c in (normalize_gtin(u) for u in r.get("upcs") or []) if c and code_count[c] == 1]
            if not ups and not sku: continue
            name = _clean_shop_name(staged.product_name(r.get("name") or ""), sku)
            name = re.sub(r"(?i)\s*[-–|(]?\s*\b(case|cs)\s*\d+\s*/\s*\d+\)?\s*$", "", name)  # "Kevin Case 2/1"
            if len(name) < 2: continue
            brand = staged.store_brand(store, r.get("brand") or "") or MAKERS.get(store, "") or (maker_of(store) or "")
            video = r.get("video") or ""
            # a maker's own hosted demo file is fine too (the drive builder downloads plain mp4s)
            hosted = maker and re.search(r"\.mp4(\?|$)", video or "", re.I)
            if video and (video_count[video] > 3 or not (re.search(r"youtu|vimeo|wistia|dropbox", video) or hosted)): video = ""
            label = "web-" + re.sub(r"^www\.|\.(com|net|us)$", "", store).replace(".", "-")
            out.append(Record(name=name, brand=brand, sku=sku, upcs=ups, category=(r.get("category") or "").split(",")[0].strip(),
                              video_url=video, video_title=name if video else "", video_channel=brand if video else "",
                              confidence="high" if video else "", sources=[label]))
    return out

if __name__ == "__main__":
    import rows as staged
    paths = sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "*.jsonl")))
    recs = records(staged.load())
    print(f"{len(recs)} records from {len(paths)} stores ({sum(1 for r in recs if r.upcs)} with barcodes, {sum(1 for r in recs if r.video_url)} with videos)")
    if "--dry" in sys.argv: sys.exit(0)
    db = ProductDB.load()
    before, ups_before, conflicts = len(db.records), sum(len(r.upcs) for r in db.records), []
    for i, rec in enumerate(recs, 1):
        db.merge_checked(rec, conflicts)
        if i % 2000 == 0: print(f"  {i} merged", flush=True)
    # Store demo videos for products the store lists without a barcode: given to the database
    # product only when it is the one product of that brand with that name, and has no video yet.
    from pf_builder.productdb import name_key as _nk
    by_name = collections.defaultdict(list)
    for rec in db.records:
        by_name[(staged.brand(rec.brand).lower(), _nk(rec.name))].append(rec)
    given = 0
    for r in staged.load():
        v = r.get("video") or ""
        if not v or r.get("upcs") or not re.search(r"youtu|vimeo|wistia", v): continue
        b = staged.store_brand(r["store"], r.get("brand") or "").lower()
        hits = by_name.get((b, _nk(staged.product_name(r["name"])))) if b else None
        if hits and len(hits) == 1 and not hits[0].video_url:
            h = hits[0]
            h.video_url, h.video_title, h.video_channel, h.confidence = v, r["name"], b.title(), "medium"
            label = "web-" + re.sub(r"^www\.|\.(com|net|us)$", "", r["store"]).replace(".", "-")
            if label not in h.sources: h.sources.append(label)
            given += 1
    print(f"{given} store demo videos given to products by exact name and brand")
    db.save()
    print(f"{len(db.records) - before} new products, {sum(len(r.upcs) for r in db.records) - ups_before} codes added, {len(conflicts)} conflicts left out")
    open(os.path.join(os.path.dirname(__file__), "conflicts.txt"), "w").write("\n".join(conflicts))
