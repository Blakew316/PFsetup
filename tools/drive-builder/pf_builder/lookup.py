"""Finding a product's demo video, SKU and brand from its name.

Searches YouTube through yt-dlp (no API key), scores every result, and keeps the
best one with a confidence level:

* **high**   – the full product name is in the title and it looks like a demo
               (right length, right kind of firework, ideally the maker's channel)
* **medium** – probably right; worth a glance
* **low**    – a guess; check it before it goes on the drive

Demo titles often carry the supplier SKU and brand ("RA530290 Archsentinels by
Raccoon Fireworks"), so the same search fills in SKU and brand when the merchant's
list only has names.
"""

from __future__ import annotations

import difflib
import json
import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Callable

from .media import default_runner, yt_dlp_command
from .productdb import name_key

# SKU prefixes we have confirmed against manufacturers' own videos.
SKU_PREFIX_BRANDS = [
    (re.compile(r"^BP\d"), "Brothers Pyrotechnics"),
    (re.compile(r"^RA\d"), "Raccoon Fireworks"),
    (re.compile(r"^P\d{4}"), "Winda Fireworks"),
]

KNOWN_BRANDS = [
    "Brothers Pyrotechnics", "Raccoon Fireworks", "Winda Fireworks", "World Class Fireworks",
    "Cutting Edge Fireworks", "Bright Star Fireworks", "Black Scorpion Fireworks",
    "Dominator Fireworks", "Showtime Fireworks", "Sky Bacon Fireworks", "Mad Ox Fireworks",
    "Boom Wow Fireworks", "Big Fireworks", "Magnum Fireworks", "Mag Value", "TNT Fireworks",
    "Shogun Fireworks", "Legend Fireworks", "Red Apple Fireworks", "Sky Pioneer",
    "Spirit of 76", "Boomer Fireworks", "Hop Kee", "Golden Bear Fireworks",
]

# Words that tell us what kind of firework a video shows.
CATEGORY_WORDS = {
    "cake": ("cake", "multishot", "multi shot", "200g", "500g", "200 gram", "500 gram", "shot"),
    "fountain": ("fountain",),
    "shell": ("shell", "shells", "artillery", "canister", "mortar"),
    "candle": ("roman candle", "candle", "ball"),
    "sparkler": ("sparkler", "sparklers"),
    "cracker": ("firecracker", "cracker", "salute", "salutes", "thunder"),
    "novelty": ("smoke", "snake", "snapper", "novelty", "ground", "spinner", "car", "drone"),
    "rocket": ("rocket", "missile"),
}
NOT_A_DEMO = ("compilation", "top 10", "top ten", "haul", "unboxing", "tier list", "ranking",
              "vs ", "versus", "full show", "shoot 20", "our show", "live stream", "podcast",
              "best of", "every ", "part 2", "review", "news", "police", "illegal", "caught",
              "fire department", "accident", "injur", "arrest", "cartoon", "shorts", "#shorts")
CONFIRMING_WORDS = ("demo", "firework", "fireworks", "1.4g", "cake", "fountain", "shell", "candle")

Searcher = Callable[[str, int], list["Candidate"]]


def category_kind(category: str) -> str | None:
    text = category.lower()
    for kind, words in (("fountain", ("fountain", "fountian")), ("shell", ("shell", "artill")),
                        ("candle", ("candle",)), ("sparkler", ("sparkler",)),
                        ("cracker", ("cracker", "salute", "firecracker")),
                        ("novelty", ("novelt",)), ("rocket", ("rocket", "missile")),
                        ("cake", ("gram", "cake", "multishot", "muiltshot", "multi"))):
        if any(w in text for w in words):
            return kind
    return None


def category_hint(category: str) -> str:
    kind = category_kind(category)
    grams = re.search(r"(200|500)\s*g", category.lower())
    if kind == "cake" and grams:
        return f"{grams.group(1)}g cake"
    return {"shell": "artillery shell", "candle": "roman candle", "cracker": "firecracker",
            "novelty": "", None: ""}.get(kind, kind or "")


def brand_from_sku(sku: str) -> str:
    sku = sku.strip().upper()
    return next((brand for pattern, brand in SKU_PREFIX_BRANDS if pattern.match(sku)), "")


@dataclass
class Candidate:
    video_id: str
    title: str
    channel: str
    duration: float | None

    @property
    def url(self) -> str:
        return f"https://www.youtube.com/watch?v={self.video_id}"


@dataclass
class Scored:
    candidate: Candidate
    score: float
    reasons: list[str] = field(default_factory=list)


@dataclass
class LookupResult:
    best: Candidate | None
    confidence: str  # high / medium / low / none
    sku: str = ""
    brand: str = ""
    alternates: list[Candidate] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)


def youtube_search(query: str, limit: int = 8, run=default_runner) -> list[Candidate]:
    result = run(yt_dlp_command() + ["--flat-playlist", "--no-warnings", "-J", f"ytsearch{limit}:{query}"])
    if result.returncode != 0 or not result.stdout.strip():
        return []
    try:
        entries = json.loads(result.stdout).get("entries") or []
    except json.JSONDecodeError:
        return []
    return [Candidate(e.get("id", ""), e.get("title") or "", e.get("channel") or e.get("uploader") or "",
                      e.get("duration")) for e in entries if e and e.get("id")]


_SKU_IN_TITLE = re.compile(r"\b(?:ME)?([A-Z]{1,3}\d{3,6}(?:/[A-Z])?)\b")
_NOT_SKU = re.compile(r"^(?:\d+[A-Z]?|[A-Z]\d{1,2}|G\d+|S\d+|RC\d+|M\d{3,5})$")


def skus_in(title: str) -> list[str]:
    found = []
    for match in _SKU_IN_TITLE.finditer(title.upper()):
        sku = match.group(1)
        if not _NOT_SKU.match(sku) and not re.match(r"^\d+(G|S|SHOTS?)$", sku):
            found.append(sku)
    return found


def _same_word(a: str, b: str) -> bool:
    """Tolerate plurals and one-letter typos: Missles/Missile, Whirley/Whirly, Jellyfishing/Jellyfishin."""
    if a == b or a.rstrip("s") == b.rstrip("s"):
        return True
    if min(len(a), len(b)) >= 5 and (a.startswith(b) or b.startswith(a)) and abs(len(a) - len(b)) <= 2:
        return True
    return min(len(a), len(b)) >= 5 and difflib.SequenceMatcher(None, a, b).ratio() >= 0.8


def _find_words(tokens: list[str], words: list[str]) -> list[int | None]:
    positions: list[int | None] = []
    for token in tokens:
        positions.append(next((i for i, w in enumerate(words) if _same_word(token, w)), None))
    return positions


BRAND_SUFFIXES = ("fireworks", "firework", "pyrotechnics", "inc", "llc", "co")


def score(candidate: Candidate, name: str, *, sku: str = "", brand: str = "", category: str = "") -> Scored:
    title = name_key(candidate.title)
    channel = name_key(candidate.channel)
    wanted = name_key(name)
    words = title.split()
    stop = ("the", "a", "of", "and", "shot", "shots", "ct")
    tokens = [t for t in wanted.split() if t not in stop and not t.isdigit()] or wanted.split()
    reasons: list[str] = []
    points = 0.0

    positions = _find_words(tokens, words)
    present = sum(1 for p in positions if p is not None)
    coverage = present / len(tokens) if tokens else 0.0
    points += 50 * coverage
    in_order = present == len(tokens) and all(
        b - a == 1 for a, b in zip(positions, positions[1:]))  # type: ignore[operator]
    if in_order:
        points += 20
        reasons.append("full name in title")
    elif coverage < 1:
        reasons.append(f"title matches {present}/{len(tokens)} name words")

    # Sizes and counts tell variants apart (Saturn Missile 25 / 100 / 250 shot).
    numbers = [t for t in wanted.split() if t.isdigit()]
    if numbers:
        if all(n in words for n in numbers):
            points += 8
        else:
            points -= 25
            reasons.append(f"different size/count (wanted {' '.join(numbers)})")

    if sku:
        if match_sku(sku, candidate.title):
            points += 30
            reasons.append("SKU in title")
        elif any(other != sku.upper() for other in skus_in(candidate.title)):
            points -= 30
            reasons.append("title shows a different SKU")

    if len(tokens) == 1 and in_order:
        # One-word names ("Frenzy", "Magic") appear inside many other products' names.
        index = positions[0]
        before = words[index - 1] if index else ""
        confirmed = any(w in title for w in CONFIRMING_WORDS)
        if before and before not in ("the", "a") and not re.match(r"^[a-z]*\d", before) \
                and before not in name_key(brand or "") and before not in ("demo", "new", "of"):
            points -= 15
            reasons.append(f"title says '{before} {tokens[0]}'")
        if not confirmed:
            points -= 10

    if brand:
        # The whole brand, not its first word: "Big King" is not BIG Fireworks' channel, and T-Sky's "t" is in
        # almost every channel name.
        brand_words = name_key(brand).split()
        joined = "".join(w for w in brand_words if w not in BRAND_SUFFIXES) or "".join(brand_words)
        if len(joined) >= 3 and joined in channel.replace(" ", ""):
            points += 15
            reasons.append("maker's own channel")
        elif len(joined) >= 3 and joined in title.replace(" ", ""):
            points += 8

    kind = category_kind(category) if category else None
    if kind:
        if any(w in title for w in CATEGORY_WORDS[kind]):
            points += 8
        other = [k for k, words in CATEGORY_WORDS.items()
                 if k not in (kind, "novelty", "cake") and any(re.search(rf"\b{re.escape(w)}\b", title) for w in words)]
        strong = [w for w in CATEGORY_WORDS[kind] if not re.search(r"\d|^shot$", w)] or list(CATEGORY_WORDS[kind])
        if other and not any(re.search(rf"\b{re.escape(w)}\b", title) for w in strong):
            points -= 20
            reasons.append(f"looks like a {other[0]}, not a {kind}")

    if candidate.duration:
        if 12 <= candidate.duration <= 150:
            points += 10
        elif candidate.duration > 420:
            points -= 30
            reasons.append("long video (likely a review or show)")
        elif candidate.duration > 150:
            points -= 5
    lowered = candidate.title.lower()
    if any(word in lowered for word in NOT_A_DEMO):
        points -= 25
        reasons.append("not a product demo")
    if "demo" in lowered:
        points += 4
    return Scored(candidate, points, reasons)


def match_sku(sku: str, title: str) -> bool:
    compact = re.sub(r"[^A-Z0-9]", "", sku.upper())
    return bool(compact) and compact in re.sub(r"[^A-Z0-9]", "", title.upper())


def lookup(name: str, *, sku: str = "", brand: str = "", category: str = "",
           search: Searcher | None = None) -> LookupResult:
    search = search or (lambda q, n: youtube_search(q, n))
    name = re.sub(r"^WC\s+", "World Class ", name.strip())
    brand = brand or brand_from_sku(sku)
    hint = category_hint(category)
    queries = []
    if sku:
        queries.append(f"{sku} {name}")
    queries.append(" ".join(p for p in (name, brand, hint, "firework") if p))
    if brand or hint:
        queries.append(f"{name} firework")

    seen: dict[str, Candidate] = {}
    ranked: list[Scored] = []
    for query in queries:
        for candidate in search(query, 8):
            if candidate.video_id in seen:
                continue
            seen[candidate.video_id] = candidate
            ranked.append(score(candidate, name, sku=sku, brand=brand, category=category))
        ranked.sort(key=lambda s: -s.score)
        if ranked and _confidence(ranked[0]) == "high":
            break

    if not ranked:
        return LookupResult(None, "none", sku, brand)

    # Learn SKU and brand from titles of results that clearly are this product.
    good = [s for s in ranked if "full name in title" in s.reasons]
    found_sku = sku or _vote([k for s in good for k in skus_in(s.candidate.title)])
    found_brand = brand or brand_from_sku(found_sku) or _vote(
        [b for s in good for b in KNOWN_BRANDS
         if name_key(b).split()[0] in name_key(s.candidate.title + " " + s.candidate.channel)])

    if found_sku and not sku:
        # Re-score with the SKU we just learned; it's the strongest signal there is.
        ranked = sorted((score(s.candidate, name, sku=found_sku, brand=found_brand, category=category)
                         for s in ranked), key=lambda s: -s.score)
    top = ranked[0]
    return LookupResult(top.candidate, _confidence(top), found_sku, found_brand,
                        [s.candidate for s in ranked[1:3]], top.reasons)


def _confidence(scored: Scored) -> str:
    full = "full name in title" in scored.reasons
    if scored.score >= 85 and full:
        return "high"
    if scored.score >= 65 and full:
        return "medium"
    if scored.score >= 45:
        return "low"
    return "none"


def _vote(values: list[str]) -> str:
    if not values:
        return ""
    value, count = Counter(values).most_common(1)[0]
    return value if count >= 2 else ""
