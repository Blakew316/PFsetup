"""Barcode normalization shared with the TV app.

The same product can reach us as UPC-A (12 digits), EAN-13 (13 digits with a
leading 0), or GTIN-14, and spreadsheets mangle codes into decimals or scientific
notation. ``match_key`` reduces all of those to one comparable key. The rules are
pinned by ``spec/barcode-vectors.json``, which the Kotlin app tests against too:
change both implementations together or scans stop matching.
"""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

_AIM_PREFIX = re.compile(r"^\][A-Za-z][0-9]")
_EXCEL_DECIMAL = re.compile(r"^(\d+)\.0+$")
_EXCEL_SCIENTIFIC = re.compile(r"^\d\.\d+[eE]\+?\d+$")
_NOT_ALNUM = re.compile(r"[^A-Za-z0-9]")


def match_key(raw: str | None) -> str:
    """Return the key used to match a scanned code to a catalog code.

    Empty input returns ``""``, which callers must treat as "never matches".
    """
    if raw is None:
        return ""
    text = str(raw).strip()
    text = _AIM_PREFIX.sub("", text)

    decimal_match = _EXCEL_DECIMAL.match(text)
    if decimal_match:
        text = decimal_match.group(1)
    elif _EXCEL_SCIENTIFIC.match(text):
        try:
            value = Decimal(text)
            if value == value.to_integral_value():
                text = format(value.to_integral_value(), "f")
        except InvalidOperation:
            pass

    text = _NOT_ALNUM.sub("", text).upper()
    if text.isdigit():
        text = text.lstrip("0") or "0"
    return text


def looks_lossy(raw: str | None) -> bool:
    """True when a code looks like Excel scientific notation that may have lost digits.

    ``6.90123E+12`` only keeps 6 significant digits of a 13-digit EAN, so the real
    code cannot be recovered. We flag it instead of guessing.
    """
    if raw is None:
        return False
    text = str(raw).strip()
    if not _EXCEL_SCIENTIFIC.match(text):
        return False
    mantissa, exponent = re.split(r"[eE]", text)
    significant = len(mantissa.replace(".", ""))
    return significant < int(exponent.lstrip("+")) + 1


def split_codes(cell: str | None) -> list[str]:
    """Split a spreadsheet cell that may list several codes (``a, b | c``).

    ``/`` is *not* a separator: supplier SKUs such as ``BP2975/G`` contain it.
    """
    if cell is None:
        return []
    parts = re.split(r"[,;|\n]+", str(cell))
    return [p.strip() for p in parts if p.strip()]
