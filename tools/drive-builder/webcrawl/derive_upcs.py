"""Barcodes worked out from item numbers, for makers whose retail barcodes spell out the item number.

Winda's P4024 carries 705108 40240 3 on the box and 705108 94024 0 on the case; T-Sky's TS5721 carries
841527 15721 7, Brothers' BP2030 687985 20301 x, Black Cat's BC2153 715244 02153 6. A rule is used only where the
products that already have both an item number and a real barcode follow it, measured again on every run from
barcodes that were not worked out here: at least 85% of at least 15 of the maker's products, and at least 90% of at
least 5 in the item-number range (letters and first digit: "TS5"), which is the check that counts: ranges differ.
T-Sky's 0xxx items mostly carry another company prefix (840142), so they get nothing.

A product with the item number but no barcode is then merged again carrying the barcodes the rule gives, through the
database's barcode-checked merge: if a barcode is already on a product whose name agrees ("100'S Jewel Strike" /
"Jewel Strike - 100 Shot"), the two were one product listed twice and are joined. A barcode already on a product with
an unrelated name, or on one with another item number, is left out and reported.

Usage: python3 webcrawl/derive_upcs.py [--dry]   (after join_copies.py)
"""
from __future__ import annotations

import collections
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pf_builder.barcode import match_key  # noqa: E402
from pf_builder.productdb import ProductDB, Record, name_key, take_better_video  # noqa: E402

DERIVED = "upc-derived"
# maker, item number pattern (group 1: letters, group 2: the digits the barcode carries), 11-digit barcode bodies
# (reviewed against the database: the share of known barcodes each template matches is printed on every run)
RULES = [
    ("Winda Fireworks", r"(P)(\d{4})", ("705108{d}0", "7051089{d}")),
    ("Bright Star Fireworks", r"(BS)-?(\d{4})", ("705108{d}6", "705108{d}8")),   # two colourways, both printed
    ("T-Sky Fireworks", r"(TS|MC)(\d{4})", ("8415271{d}",)),
    ("Mecha Fireworks", r"(MC)(\d{4})", ("8415271{d}",)),
    ("Brothers Pyrotechnics", r"(BP)[- ]?(\d{4})", ("687985{d}1",)),
    ("Black Cat Fireworks", r"(BC)[- ]?(\d{4})", ("7152440{d}",)),
    ("Miracle Fireworks", r"(M)-?(\d{3})", ("8753300{d}8",)),
    ("Magnus", r"(M)-?(\d{4})", ("8491070{d}",)),                                # M1523 -> 849107 01523 0
]


def check_digit(body: str) -> str:
    """UPC-A check digit of an 11-digit body."""
    d = [int(c) for c in body]
    return str((10 - (sum(d[-1::-2]) * 3 + sum(d[-2::-2])) % 10) % 10)


def barcode(template: str, digits: str) -> str:
    body = template.format(d=digits)
    return body + check_digit(body)


def item_range(m: re.Match) -> str:
    """"TS5" for TS5282: makers number product lines by the first digit, and a line can use another prefix."""
    return m.group(1) + m.group(2)[0]


def support(db: ProductDB, brand: str, pattern: str, template: str) -> dict[str, tuple[int, int]]:
    """(products following the template, products it could be checked on) per item-number range; "" is all."""
    tally: dict[str, list[int]] = collections.defaultdict(lambda: [0, 0])
    for r in db.records:
        m = re.fullmatch(pattern, r.sku)
        codes = {u[-12:] for u in r.upcs if u.isdigit() and len(u) in (12, 13)}
        if r.brand != brand or not m or not codes or DERIVED in r.sources:
            continue
        follows = barcode(template, m.group(2)) in codes
        for key in ("", item_range(m)):
            tally[key][0] += follows
            tally[key][1] += 1
    return {k: (f, n) for k, (f, n) in tally.items()}


def derive(db: ProductDB, min_share: float = 0.9, min_known: int = 15, min_range: int = 5,
           maker_share: float = 0.85) -> tuple[ProductDB, dict, list[str]]:
    """A database where item-number-only products of the rules' makers carry their barcodes; with counts and conflicts."""
    report: list[str] = []
    usable: dict[tuple[str, str], dict[str, list[str]]] = {}
    for brand, pattern, templates in RULES:
        for t in templates:
            tally = support(db, brand, pattern, t)
            follow, known = tally.get("", (0, 0))
            if known < min_known or follow < maker_share * known:
                report.append(f"{brand} {t}: {follow}/{known} follow, not used")
                continue
            ranges = sorted(k for k, (f, n) in tally.items() if k and n >= min_range and f >= min_share * n)
            report.append(f"{brand} {t}: {follow}/{known} follow; used for {', '.join(ranges) or 'no range'}")
            for k in ranges:
                usable.setdefault((brand, pattern), {}).setdefault(k, []).append(t)
    todo = []
    for r in db.records:
        if r.upcs:
            continue
        for brand, pattern, _ in RULES:
            m = re.fullmatch(pattern, r.sku)
            if r.brand == brand and m:
                templates = usable.get((brand, pattern), {}).get(item_range(m))
                if templates:
                    todo.append((r, [barcode(t, m.group(2)) for t in templates]))
                break
    pending = {id(r) for r, _ in todo}
    out = ProductDB([r for r in db.records if id(r) not in pending], db.path)
    counts = {"derived": 0, "joined": 0, "left_out": 0}
    conflicts: list[str] = []
    for r, codes in todo:
        keep = []
        for code in codes:
            other = next((o for o in out.all_by_code(code) if o.sku and match_key(o.sku) != match_key(r.sku)), None)
            if other is None:
                keep.append(code)
            else:
                conflicts.append(f"{code}: worked out for {r.name!r} ({r.sku}), but it is on {other.name!r} ({other.sku})")
        holders = [o for c in keep for o in out.all_by_code(c)]
        fresh = [c for c in keep if not out.all_by_code(c)]
        left, before = len(codes) - len(keep), len(conflicts)
        r.upcs = keep
        kept = out.merge_checked(r, conflicts)  # drops from r.upcs a code an unrelated product holds
        counts["left_out"] += left + len(conflicts) - before
        if kept is r:
            if r.upcs:
                r.sources.append(DERIVED)
                counts["derived"] += 1
        else:
            counts["joined"] += 1
            take_better_video(kept, r)
            if fresh and DERIVED not in kept.sources:
                kept.sources.append(DERIVED)
            # found through the maker's own barcode: a store's or distributor's name in the brand ("Winco" on a
            # Black Cat cake "By BC") gives way to the maker
            if any(o is kept for o in holders) and name_key(kept.brand) != name_key(r.brand):
                kept.brand = r.brand
    return out, {"rules": report, **counts}, conflicts


if __name__ == "__main__":
    db = ProductDB.load()
    before = len(db.records)
    new, stats, conflicts = derive(db)
    for line in stats["rules"]:
        print(line)
    print(f"{stats['derived']} products got barcodes from their item numbers; {stats['joined']} joined the product "
          f"already listed with that barcode, item number or name; {stats['left_out']} barcodes left out; "
          f"{before} -> {len(new.records)} products")
    for c in conflicts[:20]:
        print("  left out:", c)
    if "--dry" not in sys.argv:
        new.save()
