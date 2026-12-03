"""Demo videos that show another maker's product come off.

A YouTube search or a dealer channel's upload is matched to a product by its name, and many names are not a
maker's own: "10 Ball Roman Candle", "#10 Bamboo Sparklers" and "Magical Barrage" are sold by a dozen makers. So a
video stays on a product that has a maker only when
- its title or channel names that maker or carries the product's item number, or
- its title names no other maker and the product's name is the product's own (not only type, size and count words), or
- the other maker its title names shares a barcode prefix with the product or its maker (a distributor's listing of
  that maker's item; Winda and Bright Star).
Only the title can name another maker: a dealer's channel ("Boomer Fireworks", "Lew's") uploads every maker's items.
A one-word maker is named only as "<word> Fireworks" or "<word> Pyro": "Hot Sale Fireworks" is not Hot Fireworks.
Verified videos (item number or barcode seen in the video) and products without a maker are left alone.

A video that several products carry is one product's demo: it stays only on the products whose item number or own
name its title gives ("China Town / Red Snap Crackers" was the demo of 307 products, sparklers and cakes among them,
after one line's match was spread over a whole state list).

Usage: PF_CRAWL_DIR=<crawl dir> python3 webcrawl/video_check.py [--dry]   (after derive_upcs.py; the channel
listings in $PF_CRAWL_DIR/ch*/ give each video's real title)
"""
from __future__ import annotations

import collections
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pf_builder.productdb import ProductDB, Record  # noqa: E402

_NOT_A_NAME = {"fireworks", "firework", "pyrotechnics", "pyrotechnic", "co", "inc", "the", "and", "of", "usa", "llc",
               "company", "international", "intl", "brand", "products", "corp", "group", "ltd"}
# Words that say what a product is, its size or count, never which one it is.
_TYPE_WORDS = set("""
shot shots ball balls roman candle candles fountain fountains rocket rockets sparkler sparklers bamboo color colors
colored colour colours assorted assortment cone conic missile missiles saturn oz ounce inch in gram grams g cake cakes
repeater repeaters artillery shell shells canister canisters mortar mortars firecracker firecrackers cracker crackers
crackling whistling whistle whistles report reports novelty smoke ground spinner spinners bloom blooms flower flowers
helicopter helicopters parachute parachutes snap snaps popper poppers snake snakes glow red blue green white gold
golden silver purple pink orange yellow multi mini large small big jumbo super mega giant box pack packs bag roll rolls
strip piece pieces pc pcs count ct ea each case with and the of a an w by x s fireworks firework display sky aerial
aerials single double triple tube tubes finale multishot stick sticks wire wires morning glory electric sparkle tail
tails strobe strobes crackle glitter spark sparks flash flashes light lights star stars cylinder fuse safe sane
consumer professional pro demo new classic original
""".split())


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", (text or "").lower())


def maker_words(brand: str) -> list[str]:
    return [w for w in _tokens(brand) if w not in _NOT_A_NAME]


def generic_name(name: str) -> bool:
    """True when a name has no word of its own: only type, size, colour and count words ("5 Ball Roman Candle")."""
    return all(w in _TYPE_WORDS or w.isdigit() or re.fullmatch(r"\d+[a-z]{0,3}", w) for w in _tokens(name))


def _glued(tokens: list[str], joined: str) -> bool:
    """A maker's words run together at the start of a word: "#BlackCatFireworksUSA", never "...shotfireworks"."""
    return any(tok.startswith(joined) for tok in tokens)


def _names(tokens: list[str], words: list[str]) -> bool:
    """Whether a text names a maker at all: its first two words anywhere, or run together."""
    return bool(words) and (all(w in tokens for w in words[:2]) or _glued(tokens, "".join(words[:2])))


_MAKER_TAIL = ("fireworks", "firework", "pyro", "pyrotechnics")


def _names_strictly(tokens: list[str], words: list[str]) -> bool:
    """Whether a text names a maker unmistakably: two of its words in order, or one with "Fireworks" or "Pyro" after it."""
    pairs = list(zip(tokens, tokens[1:]))
    if len(words) >= 2:
        return (words[0], words[1]) in pairs or _glued(tokens, words[0] + words[1])
    return bool(words) and (any(a == words[0] and b in _MAKER_TAIL for a, b in pairs)
                            or any(_glued(tokens, words[0] + tail) for tail in _MAKER_TAIL))


def title_names(r: Record, title: list[str]) -> bool:
    """Whether a video title gives this product: its item number, or every word of its own name (or of an alias)."""
    joined = "".join(title)
    sku = "".join(_tokens(r.sku))
    if (len(sku) >= 4 or (len(sku) == 3 and not sku.isdigit())) and sku in joined:
        return True
    own = set(maker_words(r.brand))
    for name in [r.name, *r.aliases]:
        words = [w for w in _tokens(name) if w not in _TYPE_WORDS and w not in own and not re.fullmatch(r"\d+[a-z]{0,3}", w)]
        if words and all(w in title or w in joined for w in words):
            return True
    return False


def video_id(url: str) -> str:
    m = re.search(r"(?:v=|youtu\.be/|shorts/)([A-Za-z0-9_-]{11})", url or "")
    return m.group(1) if m else ""


def channel_titles(folder: str | None) -> dict[str, str]:
    """video id -> its title on YouTube, from the channel listings youtube_match.py reads ($PF_CRAWL_DIR/ch*/)."""
    titles: dict[str, str] = {}
    for f in sorted(Path(folder).glob("ch*/*.json")) if folder else []:
        try:
            data = json.loads(f.read_text(errors="replace"))
        except ValueError:
            continue
        for e in data.get("entries") or [] if isinstance(data, dict) else []:
            if isinstance(e, dict) and e.get("id") and e.get("title"):
                titles.setdefault(e["id"], e["title"])
    return titles


def shared(db: ProductDB, titles: dict[str, str] | None = None) -> list[str]:
    """A video on several products stays only on those its title gives by item number or name. The title is the one
    YouTube shows when the channel listings are at hand; otherwise the products' stored titles, and a product keeps the
    video when more than half of them give it (titles copied from each product's own name give no one)."""
    by_video: dict[str, list[Record]] = collections.defaultdict(list)
    for r in db.records:
        if r.video_url and r.confidence != "verified":
            by_video[r.video_url].append(r)
    dropped = []
    for url, rs in by_video.items():
        if len(rs) < 2:
            continue
        real = (titles or {}).get(video_id(url))
        stored = [_tokens(x.video_title) for x in rs if x.video_title]
        verdict = [title_names(r, _tokens(real)) if real else 2 * sum(title_names(r, t) for t in stored) > len(rs)
                   for r in rs]
        for r, named in zip(rs, verdict):
            if not named:
                dropped.append(f"{r.brand} | {r.name} | {(real or r.video_title)[:60]} — the demo of {len(rs)} products, "
                               "and its title gives another")
                r.video_url = r.video_title = r.video_channel = r.confidence = ""
            elif real:
                r.video_title = real
    return dropped


def check(db: ProductDB, min_products: int = 20, titles: dict[str, str] | None = None) -> list[str]:
    """Take doubtful demo videos off products in place; one note per video taken off."""
    count = collections.Counter(r.brand for r in db.records if r.brand)
    makers = {b: maker_words(b) for b, n in count.items() if n >= min_products and maker_words(b)}
    prefixes: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    for r in db.records:
        if r.brand in makers:
            for u in r.upcs:
                if u.isdigit() and len(u) in (12, 13):
                    prefixes[r.brand][u[-12:][:6]] += 1
    usual = {b: {p for p, n in c.items() if n >= 0.1 * sum(c.values())} for b, c in prefixes.items()}
    dropped = []
    for r in db.records:
        if not (r.video_url and r.brand) or r.confidence == "verified":
            continue
        toks = _tokens(f"{r.video_title} {r.video_channel}")
        own = maker_words(r.brand)
        sku = "".join(_tokens(r.sku))
        if _names(toks, own) or ((len(sku) >= 4 or (len(sku) == 3 and not sku.isdigit())) and sku in "".join(toks)):
            continue
        name_words = set(_tokens(r.name)) | {w for a in r.aliases for w in _tokens(a)}
        mine = {u[-12:][:6] for u in r.upcs if u.isdigit() and len(u) in (12, 13)} | usual.get(r.brand, set())
        title = _tokens(r.video_title)
        rivals = [b for b, w in makers.items() if b != r.brand and not set(w) <= set(own) and not set(w[:2]) <= name_words
                  and _names_strictly(title, w) and not (mine & usual.get(b, set()))]
        if rivals:
            why = f"names {rivals[0]}"
        elif generic_name(r.name):
            why = "names neither the maker nor the item number of a product with a type-only name"
        else:
            continue
        dropped.append(f"{r.brand} | {r.name} | {r.video_title[:60]} — {why}")
        r.video_url = r.video_title = r.video_channel = r.confidence = ""
    return dropped + shared(db, titles)


if __name__ == "__main__":
    db = ProductDB.load()
    notes = check(db, titles=channel_titles(os.environ.get("PF_CRAWL_DIR")))
    print(f"{len(notes)} demo videos taken off: they show another maker's product, or can't be told apart from one")
    for n in notes[:12]:
        print("  ", n)
    if "--dry" not in sys.argv:
        db.save()
