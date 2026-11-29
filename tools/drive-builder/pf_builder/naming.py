"""Video file names that carry their own barcodes.

``071234567890+071234567999__Dragon Fury.mp4`` tells the TV app which codes play
this video even when there is no catalog, so a merchant can fill the drive with
nothing but plain yt-dlp commands. The app parses the same format
(see ``docs/DRIVE_FORMAT.md``).
"""

from __future__ import annotations

import re

SEPARATOR = "__"
CODE_JOINER = "+"
_UNSAFE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
MAX_NAME_CHARS = 80


def safe_name(name: str) -> str:
    """Make a product name safe for FAT32/exFAT/NTFS file names."""
    cleaned = _UNSAFE.sub(" ", name)
    cleaned = cleaned.replace(SEPARATOR, " ").replace(CODE_JOINER, " and ")
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .")
    return cleaned[:MAX_NAME_CHARS].rstrip(" .") or "Untitled"


def safe_code(code: str) -> str:
    return re.sub(r"[^A-Za-z0-9]", "", code)


def video_stem(codes: list[str], name: str) -> str:
    code_part = CODE_JOINER.join(c for c in (safe_code(c) for c in codes) if c)
    return f"{code_part}{SEPARATOR}{safe_name(name)}"


def parse_stem(stem: str) -> tuple[list[str], str] | None:
    """Inverse of :func:`video_stem`; ``None`` if the name doesn't carry codes."""
    if SEPARATOR in stem:
        code_part, name = stem.split(SEPARATOR, 1)
    elif re.fullmatch(r"\d{6,14}", stem):
        # A bare number like "071234567890.mp4"; words like "Finale.mp4" are not codes.
        code_part, name = stem, ""
    else:
        return None
    codes = [c for c in code_part.split(CODE_JOINER) if re.fullmatch(r"[A-Za-z0-9]+", c)]
    if not codes:
        return None
    return codes, name.strip() or codes[0]
