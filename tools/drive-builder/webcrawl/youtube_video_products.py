"""Products known only from demo videos: one staged row per video title that names one product."""
import collections, glob, json, os, re, sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pf_builder.lookup import NOT_A_DEMO, skus_in
from pf_builder.productdb import name_key
from youtube_match import bkey

HERE = os.environ.get("PF_CRAWL_DIR", os.path.expanduser("~/.cache/pf-crawl"))
OUT = os.path.join(HERE, "out", "youtube-demos.jsonl")
NOISE = re.compile(r"(?i)\b(show|vlog|haul|unbox|review|compar|vs\.?|top \d+|best|worst|live|stream|buying|shopping|tent|stand|"
                   r"tour|trip|grand opening|sale|giveaway|announcement|update|new year|4th of july show|backyard show|wedding|"
                   r"reveal|reaction|test fire|testing day|part \d|episode|ep\.? ?\d|#shorts|cart|lighting|how to|safety|tutorial|"
                   r"behind the scenes|warehouse|catalog|preview of|all \d+|every)\b")
FILLER = re.compile(r"(?i)\b(demo|demonstration|video|official|new|firework(s)?|consumer|1\.4g|1\.3g|20\d\d|version|by)\b")

CODE = re.compile(r"(?<![A-Za-z0-9])((?:[A-Z]{1,5}-?\d{2,6}[A-Z0-9/-]{0,6})|(?:\d{2,4}[A-Z]{1,3}\d{0,4}))(?![A-Za-z0-9])")
WORDCODE = re.compile(r"^(NEW|HOOK|ITEM|SHOT|SHOTS|PACK|BOX|CASE|BALL|INCH|GRAM|LB|OZ|TOP|BEST|PART|EP|NO|VOL|ROUND|SET|KIT|MK|V|X|S|G)-?\d")
PRO = re.compile(r"(?i)\b(1\.3g|display shell|professional|pro use|commercial|e[- ]?match(es)?|stage|cold spark|indoor|"
                 r"firing system|time delay|chain fuse|(?:[3-9]|1[0-2])\s*(?:''|\"|inch|in)\s*(?:display\s*)?shells?)\b")
GOODCODE = lambda c: len(c) >= 4 and len(re.findall(r"\d", c)) >= 2 and not re.fullmatch(r"\d+(CM|M|MM|IN|S|G|SEC|MIN|P|K|FPS)", c)

def item_numbers(title):
    found = [c for c in skus_in(title) if " " not in c and not WORDCODE.match(c.upper())]
    head, tail = title[:24], title[-24:]
    for part in (head, tail):
        for m in CODE.finditer(part.upper()):
            c = m.group(1)
            if re.search(r"\d", c) and re.search(r"[A-Z]", c) and not re.fullmatch(r"\d+(S|G|PK|OZ|IN|MM|CT)", c.replace(" ", "")) \
               and c not in found and not re.fullmatch(r"(19|20)\d\d", c) and not WORDCODE.match(c):
                found.append(c)
    return found

def product_name(title, brand_words):
    t = re.split(r"\s+[|•]\s+", title)[0]
    for s in item_numbers(t): t = re.sub(re.escape(s), " ", t, flags=re.I)
    t = re.sub(r"(?i)\bitem\s*#?\s*", " ", t)
    t = re.sub(r"#\w*", " ", t)
    t = re.sub(r"(?i)\b(?:https?://)?(?:www\.)?[a-z0-9-]+\.(?:com|net|org|us)\S*", " ", t)
    t = re.sub(r"(?:,\s*|\s)ME\s*$", " ", t)
    t = re.sub(r"^\s*[A-Z]{1,4}-\s+", " ", t)
    t = re.sub(r"\b\d{1,3}/\d{1,3}\b", " ", t)
    t = re.sub(r"^\s*\d{2,5}\s*[.)]\s*", " ", t)                        # "3108. Big Boss"
    for w in brand_words: t = re.sub(rf"(?i)\b{re.escape(w)}\b", " ", t)
    t = FILLER.sub(" ", t)
    t = re.sub(r"\s*[-–:]\s*(roman candle|fountain|cake|repeater|500g?|200g?|aerial|shells?|rockets?|novelty|mortars?)\b.*$", "", t, flags=re.I)
    t = re.sub(r"[\[\](){}\"“”!]+", " ", t)
    t = re.sub(r"\s*[-–:,]+\s*$|^\s*[-–:,]+\s*", "", re.sub(r"\s+", " ", t)).strip(" -–:,.")
    return t

KNOWN = ["Brothers", "Raccoon", "Winda", "World Class", "Cutting Edge", "Black Cat", "Dominator", "Sky Bacon", "Mad Ox",
         "Boom Wow", "Legend", "Red Rhino", "Fox", "Phantom", "TNT", "Big Fireworks", "Space Ranger", "Miracle", "Skysong",
         "Bright Star", "Monkey Mania", "Pyro Demon", "Cannon", "Flashing", "Boomer", "Jeeton", "King Cobra", "Panda",
         "Red Apple", "Showtime", "Shogun", "Black Scorpion", "Megabanger", "Hop Kee", "Golden Bear", "Wolf Pack",
         "Firehawk", "Happy Family", "Great Grizzly", "T-Sky", "Sunwing", "Top Gun", "Riakeo", "Epic", "Elevated",
         "Pyro Max", "Big King", "Iron Claw", "Wizard", "Tako", "Bada Boom", "Lidu", "Gemstone"]

def main():
    brands = {}
    for line in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "youtube_channels.txt")):
        if "|" in line: b, h = line.strip().split("|"); brands[h + ".json"] = b
    for d in ("ch3", "ch4"):
        idx = os.path.join(HERE, d, "_index.txt")
        if not os.path.exists(idx): continue
        for line in open(idx):
            p = line.strip().split("|")
            if len(p) >= 3: brands[p[1] + ".json"] = "" if p[2].upper() == "MULTI" else p[2]
    files = glob.glob(os.path.join(HERE, "ch", "*.json")) + glob.glob(os.path.join(HERE, "ch3", "*.json")) + glob.glob(os.path.join(HERE, "ch4", "*.json"))
    seen, n = set(), 0
    with open(OUT, "w") as out:
        for f in files:
            try: d = json.load(open(f))
            except Exception: continue
            if not isinstance(d, dict): continue
            official = os.path.basename(os.path.dirname(f)) == "ch"   # the brands' own channels
            brand = brands.get(os.path.basename(f), "") if official else ""
            channel = d.get("channel") or ""
            words = [w for w in [brand, re.sub(r"(?i)\s*fireworks?$", "", brand), channel] if w]
            for e in d.get("entries") or []:
                if not e or not e.get("id") or not e.get("title"): continue
                t = e["title"]
                if any(w in t.lower() for w in NOT_A_DEMO) or NOISE.search(t): continue
                if (e.get("duration") or 60) > 420: continue
                if PRO.search(t): continue                    # professional display items are not consumer products
                codes = [c for c in item_numbers(t) if GOODCODE(c)]
                if not codes: continue                        # an item number in the title, always
                row_brand = brand if official else next((b for b in KNOWN if re.search(
                    rf"(?i)\b{re.escape(b)}\s+(fireworks?|pyrotechnics)\b|\bby\s+{re.escape(b)}\b|\(\s*{re.escape(b)}\s*\)", t)), "")
                name = product_name(t, words + ([row_brand] if row_brand else []))
                core_words = [w for w in name_key(name).split() if len(w) > 2 and not w.isdigit()]
                if re.fullmatch(r"(?i)(unbranded|untitled|assorted|assortment|new item|new items|sample|test)", name.strip()): continue
                if not (4 <= len(name) <= 50) or len(name.split()) > 7 or len(" ".join(core_words)) < 5: continue
                key = (bkey(row_brand), name_key(name), codes[0])
                if key in seen: continue
                seen.add(key)
                out.write(json.dumps({"store": "youtube-demos", "url": f"https://www.youtube.com/watch?v={e['id']}",
                    "name": name, "brand": row_brand, "sku": codes[0], "upcs": [], "price": "", "compare_at": "",
                    "currency": "", "category": "", "shots": (re.search(r"(?i)(\d{1,4})\s*-?\s*shots?", t) or [None, ""])[1],
                    "duration": "", "description": t, "video": f"https://www.youtube.com/watch?v={e['id']}", "image": "",
                    "channel": channel}) + "\n")
                n += 1
    print(n, "video-only product rows from", len(files), "channels")

if __name__ == "__main__":
    main()
