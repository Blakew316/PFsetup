"""The PF Fireworks product database.

One row per real-world product: name, brand, supplier SKU, the UPC barcodes seen
on its boxes, category, and its demo video. Nobody publishes UPCs for fireworks,
so the database learns them: every time a merchant links a scanned box to a
product (``pf-fireworks link``), that barcode is saved here and works for every
store after that.

The file ships inside the tool (``data/products.csv``) so it works offline. A
merchant's own copy can be passed with ``--db``.
"""

from __future__ import annotations

import csv
import difflib
import io
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from .barcode import match_key
from .videolinks import streamable

BUNDLED = Path(__file__).with_name("data") / "products.csv"
COLUMNS = ["name", "brand", "sku", "upcs", "category", "video_url", "video_title",
           "video_channel", "confidence", "aliases", "updated", "sources"]


def name_key(name: str) -> str:
    """Comparable form of a product name ("High Falutin'" == "high falutin")."""
    text = name.lower().replace("&", " and ")
    text = re.sub(r"['’`]", "", text)
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


# Words that say what kind of firework something is, not which one.
GENERIC_WORDS = set("""a an and the of in with by for to on
shot shots shooter cake cakes aerial aerials xl xxl gram grams g fireworks firework pack pk pc pcs piece pieces
box case assortment assorted fountain fountains candle candles roman rocket rockets repeater repeaters finale
large small mini big super mega new color colors colour multi multicolor set kit single ball balls
mortar mortars shell shells artillery canister sparkler sparklers novelty novelties""".split())


def name_words(name: str) -> set[str]:
    return {w for w in name_key(name).split() if w not in GENERIC_WORDS and not w.isdigit() and len(w) > 1}


def names_agree(a: Record, b: Record) -> bool:
    """True if two records' names share a distinctive word ("Ice Frozen" ~ "Ice Frozen 20-Shot")."""
    words_a = set().union(*(name_words(n) for n in a.names()))
    words_b = set().union(*(name_words(n) for n in b.names()))
    if not words_a or not words_b:  # e.g. "500 Gram Cake": nothing to compare, trust the code
        return True
    return bool(words_a & words_b)


VIDEO_RANK = {"verified": 3, "high": 2, "medium": 1, "low": 0, "": -1}


def take_better_video(existing: "Record", incoming: "Record") -> bool:
    """Give ``existing`` the incoming demo if it is rated higher: never a guess over a verified video."""
    if incoming.video_url and VIDEO_RANK.get(incoming.confidence, 0) > VIDEO_RANK.get(existing.confidence, -1):
        existing.video_url, existing.video_title = incoming.video_url, incoming.video_title
        existing.video_channel, existing.confidence = incoming.video_channel, incoming.confidence
        return True
    return False


@dataclass
class Record:
    name: str
    brand: str = ""
    sku: str = ""
    upcs: list[str] = field(default_factory=list)
    category: str = ""
    video_url: str = ""
    video_title: str = ""
    video_channel: str = ""
    confidence: str = ""
    aliases: list[str] = field(default_factory=list)
    updated: str = ""
    # Where this record's data came from (e.g. "va-2026", "tnt", "lookup", "scan").
    sources: list[str] = field(default_factory=list)

    def names(self) -> list[str]:
        return [self.name, *self.aliases]

    def code_keys(self) -> set[str]:
        return {k for k in (match_key(c) for c in [self.sku, *self.upcs]) if k}


class ProductDB:
    def __init__(self, records: list[Record] | None = None, path: Path | None = None):
        self.records = records or []
        self.path = path

    # ---- loading / saving -------------------------------------------------
    @classmethod
    def load(cls, path: Path | None = None) -> "ProductDB":
        path = Path(path) if path else BUNDLED
        if not path.exists():
            return cls([], path)
        records = []
        with path.open(encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                records.append(Record(
                    name=row.get("name", ""),
                    brand=row.get("brand", ""),
                    sku=row.get("sku", ""),
                    upcs=[u for u in row.get("upcs", "").split("|") if u.strip()],
                    category=row.get("category", ""),
                    video_url=streamable(row.get("video_url", "")),
                    video_title=row.get("video_title", ""),
                    video_channel=row.get("video_channel", ""),
                    confidence=row.get("confidence", ""),
                    aliases=[a for a in row.get("aliases", "").split("|") if a.strip()],
                    updated=row.get("updated", ""),
                    sources=[x for x in row.get("sources", "").split("|") if x.strip()],
                ))
        return cls(records, path)

    def save(self, path: Path | None = None) -> None:
        path = Path(path or self.path or BUNDLED)
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(COLUMNS)
        for r in sorted(self.records, key=lambda r: (r.brand.lower(), name_key(r.name))):
            writer.writerow([r.name, r.brand, r.sku, "|".join(r.upcs), r.category, streamable(r.video_url),
                             r.video_title, r.video_channel, r.confidence, "|".join(r.aliases), r.updated,
                             "|".join(r.sources)])
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(buffer.getvalue(), encoding="utf-8")

    # ---- indexes ----------------------------------------------------------
    # Code and name lookups were a scan of every record; a 10,000-product import then took
    # hours. The indexes are rebuilt whenever the record list is replaced or changes length
    # outside this class, and kept current by the merge methods below.
    def _indexes(self) -> tuple[dict, dict, dict]:
        if getattr(self, "_ix_list", None) is not self.records or self._ix_len != len(self.records):
            self._codes: dict[str, list[Record]] = {}
            self._names: dict[str, list[Record]] = {}
            self._pos: dict[int, int] = {}
            for i, r in enumerate(self.records):
                self._pos[id(r)] = i
                self._index(r)
            self._ix_list, self._ix_len = self.records, len(self.records)
        return self._codes, self._names, self._pos

    def _index(self, r: Record) -> None:
        for k in r.code_keys():
            bucket = self._codes.setdefault(k, [])
            if not any(x is r for x in bucket):
                bucket.append(r)
        for n in r.names():
            bucket = self._names.setdefault(name_key(n), [])
            if not any(x is r for x in bucket):
                bucket.append(r)

    def _reindex(self, r: Record, added: bool = False) -> None:
        if getattr(self, "_ix_list", None) is not self.records:
            return  # not built yet; the next lookup builds it
        if added:
            self._pos[id(r)] = len(self.records) - 1
            self._ix_len = len(self.records)
        self._index(r)

    def _named(self, keys: set[str]) -> list[Record]:
        """Records with one of these name keys, in database order."""
        _, names, pos = self._indexes()
        found = {id(r): r for k in keys for r in names.get(k, [])}
        return sorted(found.values(), key=lambda r: pos.get(id(r), 1 << 30))

    # ---- lookups ----------------------------------------------------------
    def all_by_code(self, code: str) -> list[Record]:
        """Every record carrying ``code`` as its item number or a barcode, in database order.

        Item numbers repeat across makers, so one code can belong to several products.
        """
        key = match_key(code)
        if not key:
            return []
        codes, _, pos = self._indexes()
        hits = [r for r in codes.get(key, []) if key in r.code_keys()]
        return sorted(hits, key=lambda r: pos.get(id(r), 1 << 30))

    def by_code(self, code: str) -> Record | None:
        hits = self.all_by_code(code)
        return hits[0] if hits else None

    def by_name(self, name: str, brand: str = "", cutoff: float = 0.88) -> Record | None:
        """Exact (normalized) name or alias first, then a close fuzzy match."""
        wanted = name_key(name)
        if not wanted:
            return None
        candidates = [r for r in self.records if not brand or not r.brand
                      or name_key(r.brand).split()[0] == name_key(brand).split()[0]]
        for record in candidates:
            if wanted in {name_key(n) for n in record.names()}:
                return record
        best, best_score = None, cutoff
        numbers = re.findall(r"\d+", wanted)
        for record in candidates:
            for known in record.names():
                if re.findall(r"\d+", name_key(known)) != numbers:
                    continue  # "5 Ball" and "10 Ball" are different products, however similar the spelling
                score = difflib.SequenceMatcher(None, wanted, name_key(known)).ratio()
                if score > best_score:
                    best, best_score = record, score
        return best

    def find(self, *, code: str = "", sku: str = "", name: str = "", brand: str = "") -> Record | None:
        return (self.by_code(code) if code else None) or (self.by_code(sku) if sku else None) \
            or (self.by_name(name, brand) if name else None)

    def suggest(self, text: str, limit: int = 6) -> list[Record]:
        """Name search for the interactive linker: substring hits first, then fuzzy."""
        wanted = name_key(text)
        scored = []
        for record in self.records:
            keys = [name_key(n) for n in record.names()]
            if any(wanted and wanted in k for k in keys):
                scored.append((2.0, record))
            else:
                score = max(difflib.SequenceMatcher(None, wanted, k).ratio() for k in keys)
                if score > 0.5:
                    scored.append((score, record))
        scored.sort(key=lambda pair: -pair[0])
        return [r for _, r in scored[:limit]]

    # ---- learning ---------------------------------------------------------
    def upsert(self, incoming: Record) -> Record:
        """Merge what we learned into an existing record, or add a new one.

        Never overwrites a verified video with a guess, and never drops codes.
        """
        existing = self.find(sku=incoming.sku, name=incoming.name, brand=incoming.brand)
        if existing is None:
            for upc in incoming.upcs:
                existing = self.by_code(upc)
                if existing:
                    break
        today = date.today().isoformat()
        if existing is None:
            incoming.updated = today
            self.records.append(incoming)
            self._reindex(incoming, added=True)
            return incoming
        for attr in ("brand", "sku", "category"):
            if not getattr(existing, attr) and getattr(incoming, attr):
                setattr(existing, attr, getattr(incoming, attr))
        for upc in incoming.upcs:
            if match_key(upc) not in existing.code_keys():
                existing.upcs.append(upc)
        if incoming.name and name_key(incoming.name) not in {name_key(n) for n in existing.names()}:
            existing.aliases.append(incoming.name)
        take_better_video(existing, incoming)
        existing.updated = today
        self._reindex(existing)
        return existing

    def merge_strict(self, incoming: Record) -> Record:
        """Bulk-import merge: joins only on the same SKU/UPC, or the exact same name and brand.

        Fuzzy name matching is fine for one merchant's list, but across thousands of
        products it would fuse different items ("Golden Flower" by two makers).
        """
        existing = None
        for code in [incoming.sku, *incoming.upcs]:
            existing = existing or (self.by_code(code) if code else None)
        if existing is None:
            keys = {name_key(n) for n in incoming.names()}
            brand = name_key(incoming.brand)
            # A brand on a record with no recorded source was guessed by the video lookup;
            # the maker's own data outranks it.
            existing = next((r for r in self._named(keys)
                             if keys & {name_key(n) for n in r.names()}
                             and (not brand or not r.brand or not r.sources or name_key(r.brand) == brand)), None)
            if existing is not None and brand and existing.brand and not existing.sources:
                existing.brand = incoming.brand
        return self._merge_into(existing, incoming)

    def _merge_into(self, existing: Record | None, incoming: Record) -> Record:
        if existing is None:
            incoming.updated = incoming.updated or date.today().isoformat()
            self.records.append(incoming)
            self._reindex(incoming, added=True)
            return incoming
        for attr in ("brand", "sku", "category"):
            if not getattr(existing, attr) and getattr(incoming, attr):
                setattr(existing, attr, getattr(incoming, attr))
        for upc in incoming.upcs:
            if match_key(upc) not in existing.code_keys():
                existing.upcs.append(upc)
        if incoming.sku and match_key(incoming.sku) not in existing.code_keys():
            existing.upcs.append(incoming.sku)  # a second item number for the same product
        if incoming.name and name_key(incoming.name) not in {name_key(n) for n in existing.names()}:
            existing.aliases.append(incoming.name)
        if incoming.video_url and not existing.video_url:
            existing.video_url, existing.video_title, existing.confidence = incoming.video_url, incoming.video_title, incoming.confidence
            existing.video_channel = existing.video_channel or incoming.video_channel
        for src in incoming.sources:
            if src not in existing.sources:
                existing.sources.append(src)
        self._reindex(existing)
        return existing

    def merge_checked(self, incoming: Record, conflicts: list[str] | None = None) -> Record:
        """:meth:`merge_strict` for web-store and catalogue imports, with two guards.

        * Item numbers repeat across makers ("P0830" means different things to two
          distributors), so a match on the item number alone also needs the names to
          share a real word; otherwise the import is kept as its own product.
        * A barcode already on a product with an unrelated name is not merged: one of
          the two sources is wrong, so it is left out and reported in ``conflicts``.
        """
        notes = conflicts if conflicts is not None else []
        # Every product holding a code is weighed, not just the first: when an item number is on two products
        # and the first is the other one, a re-import of the second was otherwise added again as a new product
        # on every run.
        for upc in list(incoming.upcs):
            owners = self.all_by_code(upc)
            if owners and not any(names_agree(o, incoming) for o in owners):
                owner = owners[0]
                notes.append(f"{upc}: {incoming.name!r} ({incoming.brand}, {'|'.join(incoming.sources)}) "
                             f"is already {owner.name!r} ({owner.brand}, {'|'.join(owner.sources)})")
                incoming.upcs.remove(upc)
        existing = next((o for u in incoming.upcs for o in self.all_by_code(u) if names_agree(o, incoming)), None)
        if existing is None and incoming.sku:
            owners = self.all_by_code(incoming.sku)
            existing = next((o for o in owners if names_agree(o, incoming)), None)
            if owners and existing is None:
                return self._merge_into(None, incoming)  # same item number, different product
        if existing is None:
            # Exact name: same brand, or a product we know nothing else about yet. A
            # same-named item from another distributor with its own item number
            # ("Tornado", "Fiesta") is a different product.
            # Nor is a second entry of the same list with its own item number: a maker that
            # lists "Saturn Missile" five times means five products.
            keys = {name_key(n) for n in incoming.names()}
            brand = name_key(incoming.brand)
            for record in self._named(keys):
                if not keys & {name_key(n) for n in record.names()}:
                    continue
                if (incoming.sku and record.sku and match_key(incoming.sku) != match_key(record.sku)
                        and set(incoming.sources) & set(record.sources)):
                    continue
                if brand and name_key(record.brand) == brand:
                    existing = record
                    break
                if not record.brand and not record.code_keys():
                    existing = existing or record
        return self._merge_into(existing, incoming)

    def learn_code(self, record: Record, code: str) -> bool:
        """Remember that ``code`` is printed on ``record``'s box. False if already known."""
        if match_key(code) in record.code_keys():
            return False
        record.upcs.append(code.strip())
        record.updated = date.today().isoformat()
        self._reindex(record)
        return True
