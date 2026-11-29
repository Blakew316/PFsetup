"""Demo videos from multi-brand channels (dealers, stores, enthusiasts) in ch3/.

high:   the product's item number (4+ characters, letters and digits) is in the title, and the names share a word
medium: the title names the brand AND, after removing brand/codes/filler, is exactly the product's name,
        with one product of that brand by that name and one video by that title on the channel
A title naming a different item number than the product's is never used.
"""
import collections, glob, json, os, re, sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pf_builder.productdb import ProductDB, Record, names_agree, name_key
from pf_builder.lookup import NOT_A_DEMO, skus_in
from youtube_match import title_core, rec_core, bkey

HERE = os.environ.get("PF_CRAWL_DIR", os.path.expanduser("~/.cache/pf-crawl"))

def main(apply=False):
    db = ProductDB.load()
    need = [r for r in db.records if not r.video_url]
    by_sku = collections.defaultdict(list)
    for r in need:
        k = re.sub(r"[^A-Z0-9]", "", (r.sku or "").upper())
        if len(k) >= 4 and re.search(r"[A-Z]", k) and re.search(r"\d", k): by_sku[k].append(r)
    by_brand_core = collections.defaultdict(list)
    for r in db.records:
        if r.brand: by_brand_core[(bkey(r.brand), rec_core(r.name))].append(r)
    brands = {bkey(r.brand): r.brand for r in db.records if r.brand}
    # channels that post one brand only: that brand is known even when a title doesn't name it
    single = {}
    for idx in [os.path.join(HERE, d, "_index.txt") for d in ("ch3", "ch4")]:
        if not os.path.exists(idx): continue
        for line in open(idx):
            p = line.strip().split("|")
            if len(p) >= 3 and p[2] and p[2].upper() != "MULTI": single[p[1]] = p[2]
    hits, stats = {}, collections.Counter()
    for f in sorted(glob.glob(os.path.join(HERE, "ch3", "*.json")) + glob.glob(os.path.join(HERE, "ch4", "*.json"))):
        try: d = json.load(open(f))
        except Exception: continue
        if not isinstance(d, dict): continue
        own = bkey(single.get(os.path.basename(f)[:-5], "") or "")
        entries = [e for e in d.get("entries") or [] if e and e.get("id") and e.get("title")]
        entries = [e for e in entries if not any(w in e["title"].lower() for w in NOT_A_DEMO) and (e.get("duration") or 60) <= 600]
        title_count = collections.Counter(name_key(e["title"]) for e in entries)
        for e in entries:
            t = e["title"]; compact = re.sub(r"[^A-Z0-9]", "", t.upper())
            codes = skus_in(t)
            # 1) item number
            for s in codes:
                for r in by_sku.get(re.sub(r"[^A-Z0-9]", "", s), []):
                    if id(r) not in hits and names_agree(r, Record(name=t)):
                        hits[id(r)] = (r, e, "high", d.get("channel", "")); stats["sku"] += 1
            # 2) brand named in the title + exact name
            if title_count[name_key(t)] != 1: continue
            tk = " " + name_key(t) + " "
            for bk, full in brands.items():
                if len(bk) < 3 or (f" {bk} " not in tk and bk != own): continue
                c = title_core(t, full)
                cands = [r for r in by_brand_core.get((bk, c), []) if not r.video_url]
                if len(c) >= 5 and len(by_brand_core.get((bk, c), [])) == 1 and cands and id(cands[0]) not in hits:
                    r = cands[0]
                    code = re.sub(r"[^A-Z0-9]", "", (r.sku or "").upper())
                    if code and codes and code not in compact: continue  # the title names another item number
                    hits[id(r)] = (r, e, "medium", d.get("channel", "")); stats["name"] += 1
    print(f"{len(need)} products without a video; {len(hits)} matched from {len(glob.glob(os.path.join(HERE, 'ch3', '*.json'))) + len(glob.glob(os.path.join(HERE, 'ch4', '*.json')))} channels "
          f"({stats['sku']} by item number, {stats['name']} by brand + exact name)")
    import random; random.seed(1)
    for r, e, c, ch in random.sample(list(hits.values()), min(15, len(hits))):
        print(f"  [{c}] {ch}: {r.brand} | {r.sku} | {r.name}  <-  {e['title']}")
    if apply:
        for r, e, c, ch in hits.values():
            r.video_url, r.video_title, r.video_channel, r.confidence = f"https://www.youtube.com/watch?v={e['id']}", e["title"], ch, c
            if "yt-dealers" not in r.sources: r.sources.append("yt-dealers")
        db.save(); print("saved")

if __name__ == "__main__":
    main(apply="--apply" in sys.argv)
