"""Maker item numbers from shops and lists whose SKU is the maker's own number -> the product database.

A retail shop's SKU is usually its own code, so to_db.py ignores it. Some shops and distributor lists use the
maker's item number as their SKU (DM226, TG0167, BP2652); this pass finds them by what they agree with and uses them.

1. Trust. A crawled source is trusted when 30 or more of the maker numbers it lists are numbers the database already
   holds for that maker, and 95% or more of those come with a name that shares a real word with the database's, or
   writes as one word what the other writes as two ("Nano Fury", "Nanofury"). Pro rows are not scored: they are
   never used, and a pro line's shop names are its type alone ("25-Shot Pro-Line Cake").
   Maker sites and the lists to_db.py already trusts are left to to_db.py; pro show scripts are never trusted.
2. Rows. A row counts with a known brand, a number in a shape the maker's own numbers often take (letters, then two or
   more digits; five or more such numbers in the database), and not a pro item: 1.3G, Finale's non-consumer sections,
   show-catalogue names ("Cake - 42s Blue Tail to Strobe", "Display Cake - 100s ..."), 62mm+ shells, 30mm single
   shots, e-match items. A number any trusted source marks as pro is left out wherever it appears: Finale files
   RA141065 under Professional and a video calls it "Proline", while a factory sheet gives no class at all.
   A SKU holding two numbers ("DM931/932", a bundle) is no item number; US Wholesale's case packs ("DM739-C") are the
   item's own number.
3. Gains. A barcode product without an item number takes the number a trusted source lists beside its barcode, when
   the names agree, the product has no maker or the same one, no other product holds the number and no source gives
   the product another number.
4. Joins. A shop listing a barcode product's barcode beside a number that a barcode-less listing of the same maker
   holds joins the two listings, when each has only that partner and their names are the same item.
5. New products. A number the database lacks becomes a product when two sources give it under agreeing names, or one
   source that is not a video title gives it. merge_checked may still join it to a product of the same name.

Numbers are written the way the maker's own numbers are in the database ("MB-8867", "DM931"), so derive_upcs.py's
item-number rules still apply to them.

Usage: python3 webcrawl/trusted_skus.py [--dry] [--sources] [--pairs] [crawl_out_dir]
       (after to_db.py; then tidy_names, unify_brands, join_copies, derive_upcs, video_check, export-web)
"""
from __future__ import annotations

import collections
import glob
import json
import os
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import rows as staged  # noqa: E402
import to_db  # noqa: E402
from join_copies import _barcodes, _rule_agrees  # noqa: E402
from pf_builder.productdb import ProductDB, Record, names_agree, take_better_video  # noqa: E402
from pf_builder.sources import _clean_shop_name, normalize_gtin  # noqa: E402

MIN_AGREE, MIN_RATE = 30, 0.95
TITLE_ONLY = {"youtube-demos"}                                         # numbers read from video titles
FINALE = "finaledb.finalefireworks.com"
NOT_CONSUMER = {"pyroscript-pgi-2019", "pyroscript-template"}          # pro show scripts (class P)
PRO = re.compile(r"(?i)\bpro\b|1\.3g|display|professional|show script|european|^P$")
PRO_NAME = re.compile(r"(?i)\b(6\d|[7-9]\d|[1-9]\d\d)\s*mm\b|\b[1-9]\d\s*mm\s+single\s+shots?\b|e-?match|1\.3g|"
                      r"\bpro[- ]?line\b|\bpro single|^display cake\b|"
                      # a show-supply catalogue names items by type and effect: "Cake - 42s Blue Tail to Strobe",
                      # "Flame - 60s Yellow (Sleeve of 5)", "1.2\" Slice Cake Red Tip and White Strobe"
                      r"^(cake|slice|fan|flame|mine|comet|meteor|shell|candle|single shot|smoke|fountain|gerb|waterfall)"
                      r"\b[^-–]{0,14}\s[-–]\s|"
                      r"\bindoor fountain\b|\bslice cake\b|\btail (to|with)\b|\btip (to|and)\b|\bsleeve of\b|"
                      r"\bvertical\b.*\bshells?\b")
CASE_SUFFIX = {"uswholesalefireworks.com": re.compile(r"-C$")}         # its case packs: "DM739-C"
CASE_NAME = re.compile(r"(?i)^wholesale fireworks? cases?\s*[-–]?\s*")
# Words that don't tell two items apart ("Tank With Crackle" is not "Tank With Report", but shares "tank" and "with").
FILLER = set("the a an of and with w s shot shots xl aerial cake cakes assortment assorted pack pcs pc ball balls gram "
             "grams g inch in breaks break by fireworks firework".split())


def norm(s: str) -> str:
    """An item number with case and punctuation gone: how two spellings of one number are compared."""
    return re.sub(r"[^A-Z0-9]", "", (s or "").upper())


def shape(s: str) -> str:
    """The number with every digit as 9: "DM931" -> "DM999"."""
    return re.sub(r"\d", "9", norm(s))


def holds_two_numbers(raw: str) -> bool:
    """"DM931/932", "BP2959 & BP2960", "TG0167 6/1": a bundle's or a pack's SKU, not one item number."""
    return bool(re.search(r"\d\s*[/,&+;]\s*[A-Z]{0,4}\d|\d\s+[A-Z]{0,4}\d", (raw or "").upper()))


def is_pro(row: dict, name: str) -> bool:
    """A pro (1.3G, show-supply or e-match) item, by the row's class or section, or by its name."""
    if any(PRO.search(str(row.get(f) or "")) for f in ("class", "fireworks_class", "section")):
        return True
    return bool(PRO_NAME.search(f"{name} {row.get('category') or ''}"))


def damaged(name: str) -> bool:
    """A name with characters lost in a spreadsheet's export: "Dark City Pack- Spawn ?it,  ??"."""
    return bool(re.search(r"\?[A-Za-z]|\s\?+\s*$|�", name or ""))


def repaired(name: str) -> str:
    """A damaged name without the words that lost characters: "Dark City Pack- Spawn ?it,  ??" -> "Dark City Pack- Spawn"."""
    if not damaged(name):
        return name
    kept = [w for w in name.split() if not re.search(r"\?[A-Za-z]|^\W*\?+\W*$|\ufffd", w)]
    return re.sub(r"[\s,;:–-]+$", "", " ".join(kept)) or name


def joined_agree(a: str, b: str) -> bool:
    """One name writes as one word what the other writes as two: "Nano Fury" ~ "Nanofury", "Boom Box" ~ "Boombox"."""
    wa, wb = re.findall(r"[a-z]+", a.lower()), re.findall(r"[a-z]+", b.lower())

    def pairs(ws):
        return {x + y for x, y in zip(ws, ws[1:]) if len(x + y) >= 6}

    return bool(pairs(wa) & set(wb) or pairs(wb) & set(wa))


def core(name: str) -> list[str]:
    return [w for w in re.findall(r"[a-z]+", staged.product_name(name).lower()) if w not in FILLER]


def same_item(a: str, b: str) -> bool:
    """Every core word of the shorter name is in the longer, or its letters run inside the longer ("Space Ship")."""
    x, y = sorted((core(a), core(b)), key=len)
    return bool(x) and (set(x) <= set(y) or "".join(x) in "".join(y))


def label(store: str) -> str:
    return "web-" + re.sub(r"^www\.|\.(com|net|us)$", "", store).replace(".", "-")


class Known:
    """What the database holds: each maker's numbers, their usual shapes and spelling, and who holds each number."""

    def __init__(self, db: ProductDB):
        self.by_number: dict[tuple[str, str], list[Record]] = collections.defaultdict(list)
        self.holder: dict[str, Record] = {}            # number (normed) -> the first product holding it
        shapes: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
        hyphens: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
        for r in db.records:
            for k in [r.sku] + [u for u in r.upcs if not normalize_gtin(u)]:   # second item numbers live in upcs
                if k:
                    self.holder.setdefault(norm(k), r)
            if r.sku and r.brand:
                b = staged.brand(r.brand).lower()
                self.by_number[(b, norm(r.sku))].append(r)
                shapes[b][shape(r.sku)] += 1
                hyphens[b][bool(re.match(r"[A-Z]+-\d", r.sku.upper()))] += 1
        self.shapes = {b: {s for s, n in c.items() if n >= 5 and re.match(r"^[A-Z]+9{2,}", s)} for b, c in shapes.items()}
        self.hyphenated = {b: c[True] > c[False] for b, c in hyphens.items()}

    def spelled(self, brand: str, number: str) -> str:
        """The number as the maker's numbers are written in the database: "MB8867" -> "MB-8867" for Megabanger."""
        k = norm(number)
        return re.sub(r"^([A-Z]+)(\d)", r"\1-\2", k) if self.hyphenated.get(brand.lower()) else k


def load_rows(path: str) -> list[dict]:
    out = []
    for line in open(path, errors="replace"):
        try:
            out.append(json.loads(line))
        except ValueError:
            pass
    return out


def score_sources(known: Known, out_dir: str) -> list[tuple[str, int, int, int, str]]:
    """(store, numbers agreeing, numbers whose names differ, new numbers, file) for each source worth scoring."""
    skip = set(to_db.MAKERS) | set(to_db.BRANDED_SKU_DOCS)
    stats = []
    for path in sorted(glob.glob(os.path.join(out_dir, "*.jsonl"))):
        if path.endswith("-recovered.jsonl"):
            continue
        rows = load_rows(path)
        store = rows[0].get("store") or "" if rows else ""
        if not rows or store in skip or store.startswith("doc-") or to_db.maker_of(store):
            continue
        agree = differ = new = 0
        seen = set()
        for r in rows:
            b, k = staged.brand(r.get("brand") or "").lower(), norm(r.get("sku"))
            if not b or len(k) < 4 or (b, k) in seen:
                continue
            seen.add((b, k))
            name = staged.product_name(r.get("name") or "")
            if is_pro(r, name):
                continue                  # never used, and named by type alone ("25-Shot Pro-Line Cake")
            hits = known.by_number.get((b, k))
            if hits:
                inc = Record(name=name, brand=b, sku=k)
                # the database's own name only: an alias would make agreement easier than the test means it to be
                if any(names_agree(Record(name=h.name, brand=h.brand, sku=h.sku), inc) or joined_agree(h.name, name)
                       for h in hits):
                    agree += 1
                else:
                    differ += 1
            elif shape(k) in known.shapes.get(b, ()):
                new += 1
        if agree + differ >= 15:
            stats.append((store, agree, differ, new, os.path.basename(path)))
    return sorted(stats, key=lambda s: -s[3])


def trusted_sources(stats) -> dict[str, str]:
    """file -> store, for the sources whose SKUs are the maker's own numbers."""
    return {fn: store for store, a, d, n, fn in stats
            if a >= MIN_AGREE and a / (a + d) >= MIN_RATE and store not in NOT_CONSUMER}


def read(row: dict, store: str, known: Known) -> tuple[str, str, str, bool] | None:
    """(brand, number normed, name, pro?) of a row whose SKU can be taken as the maker's item number; else None."""
    raw = (row.get("sku") or "").strip()
    if holds_two_numbers(raw):
        return None
    if store in CASE_SUFFIX:
        raw = CASE_SUFFIX[store].sub("", raw)
    b, k = staged.brand(row.get("brand") or ""), norm(raw)
    if not b or len(k) < 4 or shape(k) not in known.shapes.get(b.lower(), ()):
        return None
    name = _clean_shop_name(staged.product_name(CASE_NAME.sub("", row.get("name") or "")), raw)
    if len(name) < 2:
        return None
    pro = is_pro(row, name)
    # Finale's database holds every class. Its consumer section is consumer fireworks whatever the class field says
    # ("1.4G", or a type: "500g Cake", "Rocket"); is_pro reads its professional and European sections and 1.3G class;
    # its community effects are not products at all.
    if store == FINALE and not pro and row.get("section") != "Consumer Fireworks":
        return None
    return b, k, name, pro


def collect(db: ProductDB, known: Known, trusted: dict[str, str], out_dir: str):
    """What the trusted rows offer: number gains for barcode products, split listings to join, new numbers."""
    gain = collections.defaultdict(lambda: collections.defaultdict(set))    # product id -> (brand, number) -> labels
    pairs = collections.defaultdict(set)                                      # (barcode product id, number product id)
    cands = collections.defaultdict(list)                                    # (brand, number) -> rows
    rows, pro = [], set()
    for fn, store in trusted.items():
        for r in load_rows(os.path.join(out_dir, fn)):
            got = read(r, store, known)
            if got and got[3]:
                pro.add((got[0].lower(), got[1]))
            elif got:
                rows.append((r, store) + got[:3])
    for r, store, b, k, name in rows:
        if (b.lower(), k) in pro:
            continue                                      # another source says it is a pro item
        inc = Record(name=name, brand=b, sku=k)
        owners = {id(o): o for c in (normalize_gtin(u) for u in r.get("upcs") or []) if c for o in db.all_by_code(c)}
        owners = [o for o in owners.values() if names_agree(o, inc)]
        if owners:
            for o in owners:
                if not o.sku and k not in known.holder and staged.brand(o.brand).lower() in ("", b.lower()):
                    gain[id(o)][(b, k)].add(label(store))
                q = known.holder.get(k)
                # the shop lists this barcode with a number another listing holds: one item listed twice
                if (not o.sku and q is not None and q is not o and not _barcodes(q)
                        and staged.brand(q.brand).lower() == b.lower() and staged.brand(o.brand).lower() in ("", b.lower())
                        and names_agree(q, inc) and names_agree(q, o)):
                    pairs[(id(o), id(q))].add(label(store))
            continue
        if k in known.holder:
            continue
        base = re.sub(r"(?<=\d)[A-Z]+$", "", k)       # a lettered variant of a number the maker already has
        if base != k and base in known.holder and names_agree(known.holder[base], inc):
            continue
        cands[(b, k)].append(dict(r, _name=name, _store=store))
    return gain, pairs, cands


def apply_gains(db: ProductDB, known: Known, gain) -> int:
    by_id, gained = {id(o): o for o in db.records}, 0
    for pid, numbers in gain.items():
        if len(numbers) != 1:
            continue                                       # two numbers (or makers) offered for one product: left alone
        ((b, k), labels), = numbers.items()
        o = by_id[pid]
        o.sku, o.updated = known.spelled(b, k), date.today().isoformat()
        o.brand = o.brand or b                             # the shop names the maker of the barcode it lists
        o.sources += [s for s in sorted(labels) if s not in o.sources]
        db._reindex(o)
        gained += 1
    return gained


def join_pairs(db: ProductDB, pairs, show: bool = False) -> tuple[ProductDB, int, int]:
    """Each barcode-only listing joined to the number-only listing of the same item (one partner each way)."""
    by_id = {id(o): o for o in db.records}
    part_o = collections.Counter(o for o, q in pairs)
    part_q = collections.Counter(q for o, q in pairs)
    drop, joins, kept_apart = set(), 0, 0
    for (oid, qid), labels in pairs.items():
        if part_o[oid] != 1 or part_q[qid] != 1 or oid in drop or qid in drop:
            continue
        o, q = by_id[oid], by_id[qid]
        if o.sku or _rule_agrees(q, _barcodes(o)) is False or not same_item(o.name, q.name):
            kept_apart += 1
            continue
        joins += 1
        if show:
            print(f"  = {o.name[:34]:34} [{'|'.join(o.upcs)[:26]:26}] {o.brand[:12]:12} <- {q.name[:34]:34} {q.sku:10} {q.brand[:14]}")
        db._merge_into(q, o)
        take_better_video(q, o)
        q.sources += [s for s in sorted(labels) if s not in q.sources]
        drop.add(oid)
    if drop:
        db = ProductDB([r for r in db.records if id(r) not in drop], db.path)
    return db, joins, kept_apart


def new_record(known: Known, brand: str, number: str, rows: list[dict]) -> Record | None:
    """A product for a number the database lacks, or None without enough evidence."""
    stores = {r["_store"] for r in rows}
    recs = [(Record(name=r["_name"], brand=brand, sku=number), r["_store"]) for r in rows]
    two = len(stores) >= 2 and any(names_agree(x, y) for i, (x, sx) in enumerate(recs) for y, sy in recs[i + 1:] if sx != sy)
    one = len(stores) == 1 and not stores & TITLE_ONLY
    if not (two or one):
        return None
    best = min(rows, key=lambda r: (damaged(r["_name"]), r["_store"] in TITLE_ONLY, r["_store"] == FINALE))
    video = next((r.get("video") or r.get("url") for r in sorted(rows, key=lambda r: r["_store"] not in TITLE_ONLY)
                  if re.search(r"youtu|vimeo", r.get("video") or (r.get("url") if r["_store"] in TITLE_ONLY else "") or "")), "")
    return Record(name=repaired(best["_name"]), brand=brand, sku=known.spelled(brand, number), upcs=[],
                  category=(best.get("category") or "").split(",")[0].strip(), video_url=video,
                  video_title=repaired(best["_name"]) if video else "", video_channel=brand if video else "",
                  confidence="high" if video else "", sources=sorted({label(r["_store"]) for r in rows}))


def run(db: ProductDB, out_dir: str, show_sources: bool = False, show_pairs: bool = False):
    known = Known(db)
    stats = score_sources(known, out_dir)
    trusted = trusted_sources(stats)
    if show_sources:
        for store, a, d, n, fn in stats:
            mark = "*" if fn in trusted else " "
            print(f" {mark} {store[:40]:40} agree {a:4} differ {d:3} ({a / (a + d):.0%})  new {n:4}  {fn}")
    gain, pairs, cands = collect(db, known, trusted, out_dir)
    gained = apply_gains(db, known, gain)
    db, joins, kept_apart = join_pairs(db, pairs, show_pairs)
    added = merged = thin = 0
    conflicts: list[str] = []
    for (b, k), rs in cands.items():
        rec = new_record(known, b, k, rs)
        if rec is None:
            thin += 1
            continue
        before = len(db.records)
        db.merge_checked(rec, conflicts)
        if len(db.records) > before:
            added += 1
        else:
            merged += 1
    return db, dict(trusted=len(trusted), gained=gained, joins=joins, kept_apart=kept_apart, added=added,
                    merged=merged, thin=thin)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    out_dir = args[0] if args else os.path.join(os.environ.get("PF_CRAWL_DIR", os.path.expanduser("~/.cache/pf-crawl")), "out")
    db, n = run(ProductDB.load(), out_dir, "--sources" in sys.argv, "--pairs" in sys.argv)
    print(f"{n['trusted']} trusted sources; {n['gained']} barcode products took an item number; {n['joins']} barcode-only "
          f"listings joined to the number-only listing of the same item ({n['kept_apart']} kept apart); {n['added']} new "
          f"products, {n['merged']} joined an existing product by name; {n['thin']} numbers without enough evidence")
    if "--dry" not in sys.argv:
        db.save()
