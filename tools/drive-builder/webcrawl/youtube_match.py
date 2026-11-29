"""Attach demo videos from brands' own YouTube channels to products that have none.

high:   the product's item number is in the title and the names share a word
medium: after removing brand, item numbers and filler words, the title IS the product name,
        and exactly one product of that brand and one video on the channel have that name
"""
import collections, glob, json, os, re, sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))
from pf_builder.productdb import ProductDB, Record, names_agree, name_key, GENERIC_WORDS
from pf_builder.lookup import NOT_A_DEMO, skus_in, match_sku
from pf_builder.sources import canonical_brand

HERE = os.environ.get("PF_CRAWL_DIR", os.path.expanduser("~/.cache/pf-crawl"))
FILLER = set("demo video official new firework fireworks by from the consumer 1 4g 2024 2025 2026 2027 2023 2022 shot shots".split())

def bkey(b):
    w = re.sub(r"\b(fireworks?|pyrotechnics?|inc|llc)\b", " ", name_key(canonical_brand(b or ""))).split()
    return " ".join(w)  # "black cat" and "black scorpion" are different brands

def title_core(title, brand):
    t = title.split("|")[0]
    t = re.sub(r"(?i)\s+[-–]\s+.*$", "", t) if re.search(r"(?i)\s[-–]\s.*(firework|demo|brothers|raccoon|winda|class)", t) else t
    t = re.sub(r"(?i)\bby\s+[\w '&]+$", " ", t)
    for s in skus_in(t): t = re.sub(re.escape(s), " ", t, flags=re.I)
    k = name_key(t)
    bw = set(name_key(brand).split())
    words = [w for w in k.split() if w not in FILLER and w not in bw and w not in GENERIC_WORDS and not re.fullmatch(r"\d+(s|g|pk|ct|pcs?)?", w)]
    return " ".join(words)

def rec_core(name):
    k = name_key(name)
    return " ".join(w for w in k.split() if w not in FILLER and w not in GENERIC_WORDS and not re.fullmatch(r"\d+(s|g|pk|ct|pcs?)?", w))

def main(apply=False):
    brands = {h: b for b, h in (l.strip().split("|") for l in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "youtube_channels.txt")) if l.strip())}
    idx = os.path.join(HERE, "ch2", "_index.txt")
    if os.path.exists(idx):
        brands.update({k: b for b, k in (l.strip().split("|") for l in open(idx) if "|" in l)})
    db = ProductDB.load()
    need = [r for r in db.records if not r.video_url]
    by_brand = collections.defaultdict(list)
    for r in db.records: by_brand[bkey(r.brand)].append(r)
    by_sku = collections.defaultdict(list)
    for r in need:
        if r.sku and len(re.sub(r"[^A-Z0-9]", "", r.sku.upper())) >= 4: by_sku[re.sub(r"[^A-Z0-9]", "", r.sku.upper())].append(r)
    hits, stats = {}, collections.Counter()
    for f in sorted(glob.glob(os.path.join(HERE, "ch", "*.json")) + glob.glob(os.path.join(HERE, "ch2", "*.json"))):
        handle = os.path.basename(f)[:-5]
        try: d = json.load(open(f))
        except Exception: continue
        if not isinstance(d, dict): continue
        brand = brands.get(handle, d.get("channel", ""))
        entries = [e for e in d.get("entries") or [] if e.get("id") and e.get("title")]
        entries = [e for e in entries if not any(w in e["title"].lower() for w in NOT_A_DEMO) and (e.get("duration") or 60) <= 600]
        cores = collections.Counter(title_core(e["title"], brand) for e in entries)
        mine = by_brand.get(bkey(brand), [])
        rc = collections.Counter(rec_core(r.name) for r in mine)
        for e in entries:
            t = e["title"]
            # 1) item number in the title
            for s in skus_in(t):
                for r in by_sku.get(re.sub(r"[^A-Z0-9]", "", s), []):
                    probe = Record(name=t)
                    if (not r.brand or bkey(r.brand) == bkey(brand)) and names_agree(r, probe) and id(r) not in hits:
                        hits[id(r)] = (r, e, "high", handle); stats["sku"] += 1
            # 2) exact name within the brand
            c = title_core(t, brand)
            if len(c) < 5 or cores[c] != 1: continue
            compact_title = re.sub(r"[^A-Z0-9]", "", t.upper())
            title_skus = skus_in(t)
            for r in mine:
                if not r.video_url and id(r) not in hits and rec_core(r.name) == c and rc[c] == 1:
                    code = re.sub(r"[^A-Z0-9]", "", (r.sku or "").upper())
                    if code and len(code) >= 4 and code in compact_title:
                        hits[id(r)] = (r, e, "high", handle); stats["name+sku"] += 1
                    elif code and title_skus:
                        continue  # the video names a different item number: another product
                    else:
                        hits[id(r)] = (r, e, "medium", handle); stats["name"] += 1
    print(f"{len(need)} products without a video; matched {len(hits)} ({stats['sku']} by item number, {stats['name+sku']} by name and item number, {stats['name']} by exact name)")
    import random; random.seed(3)
    meds = [x for x in hits.values() if x[2] == "medium"]
    for r, e, conf, h in random.sample(meds, min(25, len(meds))): print(f"  [{conf}] {h}: {r.brand} | {r.sku} | {r.name}  <-  {e['title']}")
    print(collections.Counter(x[3] for x in hits.values()).most_common())
    if apply:
        for r, e, conf, h in hits.values():
            r.video_url = f"https://www.youtube.com/watch?v={e['id']}"
            r.video_title, r.video_channel, r.confidence = e["title"], e.get("channel") or brands.get(h, ""), conf
            if f"yt-{h.lower()}" not in r.sources: r.sources.append(f"yt-{h.lower()}")
        db.save(); print("saved")

if __name__ == "__main__":
    main(apply="--apply" in sys.argv)
