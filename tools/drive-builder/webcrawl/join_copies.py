"""Join products the database holds more than once: the same maker, the same item number and agreeing names.

Until the checked merge weighed every product holding an item number, a source imported again on a later run was
added as a new product whenever another product shared its item number: the Virginia list's "Shhhh!" BC2212 was in
the database ten times, Dominator's DM200 forty-five times. The first copy is kept; the others give it their barcodes,
names, video and sources, and are dropped.

Products without an item number are left alone: the same name from two stores with different barcodes is usually two
makers' products ("10 Ball Roman Candle"). Run after unify_brands.py, so one maker has one spelling.

A maker's product can also be listed twice under one name, once with only its item number (a catalog, a state list)
and once with only its barcode (a store): Black Cat's "Kid's Pack" ATKP-1 and "Kid's Pack" 715244001705. Those two
are joined when nothing else under that maker carries the name. For a maker whose barcodes spell out the item number
(derive_upcs.RULES), the barcode also has to be the maker's and carry the item number, unit or case code.

Usage: python3 webcrawl/join_copies.py [--dry]
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pf_builder.barcode import match_key  # noqa: E402
from pf_builder.productdb import ProductDB, Record, name_key, names_agree, take_better_video  # noqa: E402
from derive_upcs import RULES  # noqa: E402


def join_copies(db: ProductDB) -> tuple[ProductDB, int]:
    """The database with each product once, and how many copies were joined into the product they repeat."""
    out = ProductDB([], db.path)
    kept: dict[tuple[str, str], list[Record]] = {}
    joined = 0
    for r in db.records:
        code = match_key(r.sku)
        group = kept.setdefault((name_key(r.brand), code), []) if code else []
        target = next((k for k in group if names_agree(k, r)), None)
        if target is None:
            out.records.append(r)
            if code:
                group.append(r)
            continue
        out._merge_into(target, r)
        joined += 1
        take_better_video(target, r)  # the best-rated demo any copy had (a maker's verified video over a guess)
    return out, joined


def _barcodes(r: Record) -> list[str]:
    """Real barcodes: all digits, 8, 12, 13 or 14 long. (The upcs column also holds second item numbers.)"""
    return [u for u in r.upcs if u.isdigit() and len(u) in (8, 12, 13, 14)]


def _upc_a(codes: list[str]) -> list[str]:
    """The 12-digit UPC-A form of each code that has one."""
    out = []
    for u in codes:
        if len(u) == 12:
            out.append(u)
        elif len(u) in (13, 14) and set(u[:len(u) - 12]) == {"0"}:
            out.append(u[-12:])
    return out


def _rule_agrees(item: Record, codes: list[str]) -> bool | None:
    """None if no maker rule covers the item number; else whether a barcode is the maker's and carries the number."""
    for brand, pattern, templates in RULES:
        m = re.fullmatch(pattern, item.sku)
        if brand == item.brand and m:
            prefixes = {t[:6] for t in templates}
            return any(c[:6] in prefixes and m.group(2) in c[6:11] for c in _upc_a(codes))
    return None


def join_split_listings(db: ProductDB) -> tuple[ProductDB, int, list[str]]:
    """The database with each maker's item-number-only and barcode-only listing of one name joined; with notes on the
    pairs kept apart: a maker's barcode rule disagrees, or the barcode's company prefix is not one the maker uses."""
    holders: dict[tuple[str, str], set[int]] = {}
    prefixes: dict[str, dict[str, int]] = {}
    by_id = {id(r): r for r in db.records}
    for r in db.records:
        if not r.brand:
            continue
        b = name_key(r.brand)
        for n in {name_key(r.name), *(name_key(a) for a in r.aliases)} - {""}:
            holders.setdefault((b, n), set()).add(id(r))
        for c in {c[:6] for c in _upc_a(_barcodes(r))}:
            prefixes.setdefault(b, {}).setdefault(c, 0)
            prefixes[b][c] += 1
    drop, joined, skipped = set(), 0, []
    for (b, n), ids in holders.items():
        if len(ids) != 2 or ids & drop:
            continue
        rs = [by_id[i] for i in ids]
        if name_key(rs[0].name) != n or name_key(rs[1].name) != n:
            continue                                  # the name is an alias of one: not both listings' own name
        items = [r for r in rs if r.sku and not _barcodes(r)]
        stores = [r for r in rs if _barcodes(r) and not r.sku]
        if len(items) != 1 or len(stores) != 1:
            continue
        item, store = items[0], stores[0]
        codes = _barcodes(store)
        agrees = _rule_agrees(item, codes)
        if agrees is False:
            skipped.append(f"{item.name!r} {item.sku}: {', '.join(codes)} is not the maker's barcode for it")
            continue
        if agrees is None:
            own = {c[:6] for c in _upc_a(codes)}
            seen = {p: k - (p in own) for p, k in prefixes.get(b, {}).items()}
            if own and sum(seen.values()) >= 5 and not any(seen.get(p, 0) for p in own):
                skipped.append(f"{item.name!r} {item.sku}: {', '.join(codes)} has a company prefix {item.brand} "
                               "is not seen using")
                continue
        db._merge_into(item, store)
        take_better_video(item, store)
        drop.add(id(store))
        joined += 1
    return ProductDB([r for r in db.records if id(r) not in drop], db.path), joined, skipped


if __name__ == "__main__":
    db = ProductDB.load()
    before = len(db.records)
    new, joined = join_copies(db)
    new, split, skipped = join_split_listings(new)
    print(f"{joined} copies joined into the product they repeat, {split} item-number and barcode listings of one name "
          f"joined ({len(skipped)} kept apart by a maker's barcode or company prefix): {before} -> {len(new.records)} products")
    for s in skipped[:10]:
        print("  kept apart:", s)
    if "--dry" not in sys.argv:
        new.save()
