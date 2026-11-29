"""Checking a finished drive before it goes to the store."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from . import CATALOG_JSON, VIDEOS_DIR
from . import catalog as catalog_io
from .media import MediaError, default_runner, probe
from .naming import parse_stem


@dataclass
class Check:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    products: int = 0
    loose_videos: int = 0

    @property
    def ok(self) -> bool:
        return not self.errors


def validate(library: Path, *, deep: bool = True, run=default_runner) -> Check:
    check = Check()
    videos = library / VIDEOS_DIR
    if not library.exists():
        check.errors.append(f"{library} does not exist")
        return check
    if not videos.exists():
        check.errors.append(f"no {VIDEOS_DIR}/ folder inside {library}")
        return check

    try:
        catalog = catalog_io.load(library)
    except ValueError as error:
        check.errors.append(f"{CATALOG_JSON} is damaged: {error}")
        return check
    check.products = len(catalog.products)

    seen: dict[str, str] = {}
    listed = set()
    for product in catalog.products:
        for key in product.keys:
            if key in seen and seen[key] != product.name:
                check.errors.append(f"code {key} is on both {seen[key]!r} and {product.name!r}")
            seen.setdefault(key, product.name)
        path = library / product.video
        listed.add(path.resolve())
        if not path.exists():
            check.errors.append(f"{product.name}: video file missing ({product.video})")
            continue
        if deep:
            try:
                info = probe(path, run)
                if not info.tv_safe:
                    check.warnings.append(
                        f"{product.name}: {info.video_codec}/{info.audio_codec} {info.height}p may not play on every TV box"
                    )
            except MediaError as error:
                check.errors.append(f"{product.name}: {error}")

    for video in sorted(videos.iterdir()):
        if video.resolve() in listed or video.name.startswith("."):
            continue
        if video.suffix.lower() not in (".mp4", ".m4v", ".mkv", ".webm", ".mov"):
            continue
        parsed = parse_stem(video.stem)
        if parsed is None:
            check.warnings.append(f"{video.name}: not in the catalog and its name has no barcode, so it will never play")
            continue
        codes, _ = parsed
        check.loose_videos += 1
        for code in codes:
            from .barcode import match_key
            if match_key(code) in seen:
                check.warnings.append(f"{video.name}: code {code} is already in the catalog; the catalog entry wins")
        if video.suffix.lower() != ".mp4":
            check.warnings.append(f"{video.name}: .mp4 plays most reliably; run 'pf-fireworks fix' to convert")
    return check
