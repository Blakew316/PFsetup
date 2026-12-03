"""One spelling per brand in the product database: "'76 Pro Line"/"76 Pro Line", "T Sky"/"T-SKY",
"Powder Keg"/"Powder Keg Fireworks" become the most common spelling; known misspellings ("Racoon", a cut-off
"Red Lanter", "Jake'S Wolrd Class") join their brand. Placeholders ("Vendor-Unknown", "China Generic") are cleared."""
import collections, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pf_builder.productdb import ProductDB

PLACEHOLDERS = re.compile(r"(?i)^(not tracked|not specified|n/?a|none|unknown|vendor[- ]?unknown|other|assorted|various|"
                          r"(china )?generic|private label|no brand|unbranded|tbd|\d{3}-get ?pyro)$")
# misspellings that name a known brand, keyed like key() below
MISSPELT = {"racoon": "raccoon", "redlanter": "redlantern", "jakeswolrdclass": "worldclass", "jakesworldclass": "worldclass",
            "wolrdclass": "worldclass", "brother": "brothers", "phaantom": "phantom", "miricle": "miracle", "micacle": "miracle",
            "cuttingegde": "cuttingedge", "sunwings": "sunwing", "showtim": "showtime", "firehowk": "firehawk",
            "moneymania": "monkeymania", "fishermen": "fisherman", "riako": "riakeo", "forword": "forward", "mightmax": "mightymax",
            "spiritof78": "spiritof76", "jekes": "jakes", "thegreatamerica": "thegreatamerican", "jissan": "jisan",
            "smokingalian": "smokingalien", "venon": "venom", "flamethower": "flamethrower", "windmil": "windmill",
            "ironmanim": "ironman"}

def key(brand: str) -> str:
    k = brand.lower().replace("’", "'")
    k = re.sub(r"\b(fireworks?|pyrotechnics?|inc|llc|co|company|brand)\b", " ", k)
    k = re.sub(r"[^a-z0-9]", "", k)
    return MISSPELT.get(k, k)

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
