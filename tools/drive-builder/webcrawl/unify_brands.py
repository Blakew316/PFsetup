"""One spelling per brand in the product database: "'76 Pro Line"/"76 Pro Line", "T Sky"/"T-SKY",
"Powder Keg"/"Powder Keg Fireworks" become the most common spelling. Placeholders are cleared."""
import collections, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pf_builder.productdb import ProductDB

PLACEHOLDERS = re.compile(r"(?i)^(not tracked|n/?a|none|unknown|other|assorted|various|generic|tbd|\d{3}-get ?pyro)$")

def key(brand: str) -> str:
    k = brand.lower().replace("’", "'")
    k = re.sub(r"\b(fireworks?|pyrotechnics?|inc|llc|co|company|brand)\b", " ", k)
    return re.sub(r"[^a-z0-9]", "", k)

def unify(db: ProductDB) -> int:
    counts = collections.Counter(r.brand for r in db.records if r.brand)
    best = {}
    for b, n in counts.most_common():
        best.setdefault(key(b), b)  # most common spelling first
    changed = 0
    for r in db.records:
        if not r.brand: continue
        new = "" if PLACEHOLDERS.match(r.brand.strip()) else best.get(key(r.brand), r.brand)
        if new != r.brand:
            r.brand, changed = new, changed + 1
    return changed

if __name__ == "__main__":
    db = ProductDB.load()
    before = len({r.brand for r in db.records if r.brand})
    n = unify(db)
    db.save()
    print(f"{n} products re-spelled; brands {before} -> {len({r.brand for r in db.records if r.brand})}")
