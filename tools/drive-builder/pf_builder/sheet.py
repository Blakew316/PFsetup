"""Reading the merchant's product spreadsheet.

Merchants send whatever they have: CSV exports, Excel workbooks, columns named
"UPC", "Barcode", "Item #", "YouTube link". We map those onto one ``ProductRow``
shape and report problems per row instead of failing the whole sheet.
"""

from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass, field
from pathlib import Path

from .barcode import looks_lossy, match_key, split_codes

# Header aliases, compared after lowercasing and stripping non-letters.
COLUMN_ALIASES: dict[str, tuple[str, ...]] = {
    "codes": ("code", "codes", "upc", "upcs", "barcode", "barcodes", "ean", "gtin",
              "productcode", "upccode"),
    # Supplier item numbers (BP2453, RA530290). Scannable when stores label with them,
    # and the best search key for finding the manufacturer's demo video.
    "sku": ("sku", "skus", "itemnumber", "itemno", "item", "model", "partnumber"),
    "name": ("name", "product", "productname", "item name", "itemname", "title"),
    "source": ("url", "link", "youtube", "youtubelink", "youtubeurl", "video", "videourl",
               "videolink", "demo", "demolink", "demourl", "file", "source"),
    "brand": ("brand", "manufacturer", "maker", "vendor", "company"),
    "category": ("category", "type", "producttype", "class"),
    "shots": ("shots", "shotcount", "numberofshots", "shot"),
    "price": ("price", "retail", "retailprice", "msrp", "saleprice"),
    "description": ("description", "notes", "details", "effects description", "effectsdescription"),
    "effects": ("effects", "effect", "colors", "tags"),
    "start": ("start", "starttime", "trimstart", "from"),
    "end": ("end", "endtime", "trimend", "to", "until"),
    "cost": ("cost", "casecost", "wholesale", "ourcost"),
}


# Columns our own tools write that carry no product data; ignored without a warning.
INFORMATIONAL = {"match", "videotitle", "videochannel", "alternate1", "alternate2", "note", "notes2"}


def _norm_header(header: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(header or "").lower())


_ALIAS_LOOKUP = {
    _norm_header(alias): field_name
    for field_name, aliases in COLUMN_ALIASES.items()
    for alias in aliases
}


@dataclass
class ProductRow:
    """One product line from the spreadsheet (row numbers are 1-based, header = 1)."""

    row: int
    codes: list[str]
    name: str
    source: str
    sku: str = ""
    cost: str = ""
    brand: str = ""
    category: str = ""
    shots: int | None = None
    price: str = ""
    description: str = ""
    effects: list[str] = field(default_factory=list)
    start: float | None = None
    end: float | None = None
    problems: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def all_codes(self) -> list[str]:
        """Barcodes plus the SKU, so a box labelled with either one plays the demo."""
        codes = list(self.codes)
        if self.sku and match_key(self.sku) not in {match_key(c) for c in codes}:
            codes.append(self.sku)
        return codes

    @property
    def keys(self) -> list[str]:
        return [k for k in (match_key(c) for c in self.all_codes) if k]

    @property
    def ok(self) -> bool:
        return not self.problems


@dataclass
class SheetResult:
    rows: list[ProductRow]
    unknown_columns: list[str]
    missing_columns: list[str]

    @property
    def good(self) -> list[ProductRow]:
        return [r for r in self.rows if r.ok]

    @property
    def bad(self) -> list[ProductRow]:
        return [r for r in self.rows if not r.ok]


def parse_time(text: str | None) -> float | None:
    """Parse ``75``, ``1:15``, ``0:01:15`` or ``1m15s`` into seconds."""
    if text is None:
        return None
    value = str(text).strip().lower()
    if not value:
        return None
    if re.fullmatch(r"\d+(\.\d+)?", value):
        return float(value)
    if re.fullmatch(r"\d+(:\d{1,2}){1,2}(\.\d+)?", value):
        total = 0.0
        for part in value.split(":"):
            total = total * 60 + float(part)
        return total
    match = re.fullmatch(r"(?:(\d+)h)?\s*(?:(\d+)m)?\s*(?:(\d+(?:\.\d+)?)s)?", value)
    if match and any(match.groups()):
        h, m, s = (float(g) if g else 0.0 for g in match.groups())
        return h * 3600 + m * 60 + s
    raise ValueError(f"can't read time {text!r} (use seconds or mm:ss)")


def _parse_shots(text: str) -> int | None:
    digits = re.search(r"\d+", text or "")
    return int(digits.group()) if digits else None


def _cell(value) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        # openpyxl hands back 71234567890.0 for numeric barcode cells.
        return str(int(value))
    return str(value).strip()


def _read_table(path: Path) -> list[list[str]]:
    suffix = path.suffix.lower()
    if suffix in (".xlsx", ".xlsm"):
        from openpyxl import load_workbook

        workbook = load_workbook(path, read_only=True, data_only=True)
        sheet = workbook.worksheets[0]
        table = [[_cell(v) for v in row] for row in sheet.iter_rows(values_only=True)]
        workbook.close()
        return table
    if suffix in (".csv", ".txt", ".tsv"):
        raw = path.read_bytes()
        for encoding in ("utf-8-sig", "cp1252", "latin-1"):
            try:
                text = raw.decode(encoding)
                break
            except UnicodeDecodeError:
                continue
        dialect = csv.excel_tab if suffix == ".tsv" or ("\t" in text.splitlines()[0] if text else False) else csv.excel
        return [[c.strip() for c in row] for row in csv.reader(io.StringIO(text), dialect)]
    raise ValueError(f"unsupported spreadsheet type {path.suffix!r} (use .csv or .xlsx)")


def read_sheet(path: str | Path) -> SheetResult:
    """Read and validate a merchant spreadsheet."""
    path = Path(path)
    table = [row for row in _read_table(path) if any(c.strip() for c in row)]
    if not table:
        return SheetResult([], [], ["codes", "name", "source"])

    header = table[0]
    mapping: dict[int, str] = {}
    unknown: list[str] = []
    for index, title in enumerate(header):
        field_name = _ALIAS_LOOKUP.get(_norm_header(title))
        if field_name and field_name not in mapping.values():
            mapping[index] = field_name
        elif title.strip() and _norm_header(title) not in INFORMATIONAL:
            unknown.append(title.strip())
    missing = [f for f in ("codes", "name", "source") if f not in mapping.values()]

    rows: list[ProductRow] = []
    for offset, values in enumerate(table[1:], start=2):
        data = {name: (values[i] if i < len(values) else "") for i, name in mapping.items()}
        row = ProductRow(
            row=offset,
            codes=split_codes(data.get("codes")),
            name=re.sub(r"\s+", " ", data.get("name", "")).strip(),
            source=data.get("source", "").strip(),
            sku=data.get("sku", "").strip(),
            cost=data.get("cost", "").strip(),
            brand=data.get("brand", "").strip(),
            category=data.get("category", "").strip(),
            shots=_parse_shots(data.get("shots", "")),
            price=data.get("price", "").strip(),
            description=data.get("description", "").strip(),
            effects=[e.strip() for e in re.split(r"[,;|]", data.get("effects", "")) if e.strip()],
        )
        if not row.all_codes:
            row.problems.append("no product code (scan the box with 'pf-fireworks link')")
        elif not row.keys:
            row.problems.append(f"product code {row.all_codes[0]!r} has no letters or digits")
        for code in row.codes:
            if looks_lossy(code):
                row.problems.append(
                    f"code {code!r} was shortened by Excel; format the column as Text and re-type it"
                )
        if not row.name:
            row.problems.append("no product name")
        if not row.source:
            row.problems.append("no video link")
        elif not re.match(r"^https?://", row.source, re.I) and not (path.parent / row.source).exists():
            row.problems.append(f"video {row.source!r} is not a web link or a file next to the spreadsheet")
        try:
            row.start = parse_time(data.get("start"))
            row.end = parse_time(data.get("end"))
        except ValueError as error:
            row.problems.append(str(error))
        if row.start is not None and row.end is not None and row.end <= row.start:
            row.problems.append("trim end is before trim start")
        rows.append(row)

    _flag_duplicate_codes(rows)
    return SheetResult(rows, unknown, missing)


def _flag_duplicate_codes(rows: list[ProductRow]) -> None:
    first_seen: dict[str, ProductRow] = {}
    for row in rows:
        for key in row.keys:
            if key in first_seen and first_seen[key] is not row:
                row.problems.append(
                    f"code {key} is already used by row {first_seen[key].row} ({first_seen[key].name})"
                )
            else:
                first_seen.setdefault(key, row)
