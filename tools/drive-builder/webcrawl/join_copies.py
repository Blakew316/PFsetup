"""Join products the database holds more than once: the same maker, the same item number and agreeing names.

Until the checked merge weighed every product holding an item number, a source imported again on a later run was
added as a new product whenever another product shared its item number: the Virginia list's "Shhhh!" BC2212 was in
the database ten times, Dominator's DM200 forty-five times. The first copy is kept; the others give it their barcodes,
names, video and sources, and are dropped.

Products without an item number are left alone: the same name from two stores with different barcodes is usually two
makers' products ("10 Ball Roman Candle"). Run after unify_brands.py, so one maker has one spelling.

Usage: python3 webcrawl/join_copies.py [--dry]
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pf_builder.barcode import match_key  # noqa: E402
from pf_builder.productdb import ProductDB, Record, name_key, names_agree  # noqa: E402


RANK = {"verified": 3, "high": 2, "medium": 1, "low": 0, "": -1}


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
        # the product keeps the best-rated demo any copy had (a maker's verified video over a name-matched one)
        if r.video_url and RANK.get(r.confidence, 0) > RANK.get(target.confidence, -1):
            target.video_url, target.video_title = r.video_url, r.video_title
            target.video_channel, target.confidence = r.video_channel, r.confidence
    return out, joined


if __name__ == "__main__":
    db = ProductDB.load()
    before = len(db.records)
    new, joined = join_copies(db)
    print(f"{joined} copies joined into the product they repeat: {before} -> {len(new.records)} products")
    if "--dry" not in sys.argv:
        new.save()
