"""Pack and case text, and shop promotions, out of the product names already in the database.

Price lists and wholesale shops put the case pack after a name ("Hot Dog 16/1", "10 Ball Blue Candle(Case Pack:24/6)",
"Earth Shaker By SC (Case - 2 Units)") and one shop starts every name with "Wholesale Fireworks". New rows lose that
text when they are merged (rows.product_name); this pass cleans the names merged before that rule existed, aliases
included. A size ("Artillery Shells 1 3/4") and a ratio that is a name ("Never Forget 9/11") stay.

Usage: python3 webcrawl/tidy_names.py [--dry]   (before unify_brands.py)
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from pf_builder.productdb import ProductDB  # noqa: E402
from rows import tidy_name  # noqa: E402


def tidy(db: ProductDB) -> int:
    """Clean every name and alias in place; how many products changed."""
    changed = 0
    for r in db.records:
        name = tidy_name(r.name)
        aliases: list[str] = []
        for a in r.aliases:
            a = tidy_name(a)
            if a and a.lower() != name.lower() and a.lower() not in (x.lower() for x in aliases):
                aliases.append(a)
        if name != r.name or aliases != r.aliases:
            r.name, r.aliases = name, aliases
            changed += 1
    return changed


if __name__ == "__main__":
    db = ProductDB.load()
    n = tidy(db)
    print(f"{n} product names or aliases lost pack text, a promotion or a shop's prefix")
    if "--dry" not in sys.argv:
        db.save()
