"""Product lists in and out: receipts, inventory sheets, and the standard products.csv.

``products.csv`` is the one working file a merchant (or PF staff) edits. Every
command that changes product data reads it and writes it back in this layout,
so ``find-videos`` → ``link`` → ``build`` can be run in any order, any number of
times.
"""

from __future__ import annotations

import csv
import io
import re
from pathlib import Path

from .sheet import ProductRow

COLUMNS = ["code", "sku", "name", "brand", "category", "video_url", "match",
           "video_title", "video_channel", "alternate_1", "alternate_2", "start", "end",
           "shots", "price", "description"]


def _fmt_time(seconds: float | None) -> str:
    if seconds is None:
        return ""
    minutes, secs = divmod(int(round(seconds)), 60)
    return f"{minutes}:{secs:02d}"


def write_products(rows: list[ProductRow], path: Path, extra: dict[int, dict] | None = None) -> None:
    """Write rows in the standard layout. ``extra`` maps row number -> lookup columns."""
    extra = extra or {}
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(COLUMNS)
    for row in rows:
        more = extra.get(row.row, {})
        writer.writerow([
            " | ".join(row.codes), row.sku, row.name, row.brand, row.category, row.source,
            more.get("match", ""), more.get("video_title", ""), more.get("video_channel", ""),
            more.get("alternate_1", ""), more.get("alternate_2", ""),
            _fmt_time(row.start), _fmt_time(row.end),
            row.shots if row.shots is not None else "", row.price, row.description,
        ])
    Path(path).write_text(buffer.getvalue(), encoding="utf-8")


_RECEIPT_SKU = re.compile(r"^\s*SKU\s*[:#]?\s*(\S+)\s*$", re.I)
_MONEY_OR_QTY = re.compile(r"^\s*(\$?\d[\d,]*(\.\d+)?|x?\d+)\s*$", re.I)
_RECEIPT_NOISE = re.compile(
    r"^(order|items|total|subtotal|tax|pickup|delivery|payment|thank|united states|order comments)\b", re.I)


def parse_receipt(text: str) -> list[ProductRow]:
    """Pull products out of supplier order text ("Light Brigade" / "SKU : BP2453").

    Prices on supplier receipts are what the store paid, so they are *not* copied
    into the customer-facing price.
    """
    rows: list[ProductRow] = []
    lines = [line.strip() for line in text.splitlines()]
    last_name = ""
    for line in lines:
        if not line:
            continue
        sku = _RECEIPT_SKU.match(line)
        if sku and last_name:
            rows.append(ProductRow(row=len(rows) + 2, codes=[], sku=sku.group(1), name=last_name, source=""))
            last_name = ""
            continue
        if _MONEY_OR_QTY.match(line) or _RECEIPT_NOISE.match(line) or "@" in line:
            continue
        # A product name line may carry quantity and price on the same line.
        last_name = re.sub(r"\s+\d+\s+\$?[\d,]+\.\d{2}\s*$", "", line).strip()
    return rows
