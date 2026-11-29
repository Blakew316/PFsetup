"""Read supplier price lists (XLSX/XLS) into products.

Suppliers each lay their list out differently, so columns are found by their headers'
meaning, not position: item number, name, barcodes (item and case), demo video, category,
shots, duration and description. Sheets in one file that describe the same items (a
price sheet plus a "videos and UPC" sheet) are combined by item number. Price, cost and
order columns are never read: wholesale pricing stays out of the product database.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from .sources import normalize_gtin

# Brand a file belongs to, from its name, when the sheet doesn't say.
FILE_BRANDS = [
    (r"black.?cat", "Black Cat Fireworks"), (r"brothers", "Brothers Pyrotechnics"),
    (r"\bfox\b|_fox_", "Fox Fireworks"), (r"legend", "Legend Fireworks"),
    (r"space.?ranger", "Space Ranger Fireworks"), (r"miracle", "Miracle Fireworks"),
    (r"king.?cobra", "King Cobra Fireworks"), (r"jeeton", "Jeeton Fireworks"),
    (r"raccoon", "Raccoon Fireworks"), (r"winda", "Winda Fireworks"),
    (r"usapricelist|skysong", "Skysong Fireworks"), (r"world.?class", "World Class Fireworks"),
]
# Section headings inside a list that switch the brand for the rows below them.
SECTION_BRANDS = [
    (r"bright\s*star", "Bright Star Fireworks"), (r"\bwinda\b", "Winda Fireworks"),
    (r"\bpanda\b", "Panda Fireworks"), (r"monkey\s*mania", "Monkey Mania Fireworks"),
    (r"\braccoon\b", "Raccoon Fireworks"),
]

# FAR-style lists: one sheet per brand, item-number column headed with the sheet's code.
SHEET_BRANDS = {"BM": "Boomer Fireworks", "WC": "World Class Fireworks", "CE": "Cutting Edge Fireworks"}
# Brand prefixes on product names (distributor stock lists): "WC Texas Sized Pop Rocket".
NAME_PREFIX_BRANDS = {"WC": "World Class Fireworks", "BMR": "Boomer Fireworks", "BP": "Brothers Pyrotechnics"}
# Short brand codes in distributor lists (Winco). Codes we can't be sure of are left blank.
BRAND_CODES = {"bc": "Black Cat Fireworks", "fox": "Fox Fireworks", "bros": "Brothers Pyrotechnics",
               "lg": "Legend Fireworks", "win": "Winda Fireworks", "zen": "Zen Fireworks"}
# Item-number prefixes that belong to a second brand in the same list.
SKU_BRANDS = [(r"^MM", "Monkey Mania Fireworks")]

def _norm(value) -> str:
    return re.sub(r"[^a-z0-9#]", "", str(value or "").lower())

ITEM = {"itemno", "itemnumber", "itemsno", "item#", "item", "stock#", "stockno", "itemno#",
        "sku", "sku#", "skuitem#", "skuitemno"}
NAME_FIRST = {"itemname", "name", "productname"}
NAME_SECOND = {"description", "itemdescription", "descriptions"}
CATEGORY = {"category", "itemcategory", "productcategory", "contents", "type"}
SHOTS = {"shots", "shot"}
BRAND = {"brand"}
SKIP_WORDS = ("price", "cost", "fob", "qty", "quantity", "amount", "subtotal", "total", "cbm",
              "weight", "gw", "kg", "order", "exfc", "exfx", "ex/", "testing", "case", "unit")

@dataclass
class Item:
    sku: str
    name: str = ""
    brand: str = ""
    upcs: list[str] = field(default_factory=list)       # printed on the item
    case_upcs: list[str] = field(default_factory=list)  # printed on the shipping case
    category: str = ""
    shots: str = ""
    duration: str = ""
    video: str = ""
    description: str = ""
    source: str = ""
    alt: str = ""       # the supplier's own code when the list also has a distributor number

    def absorb(self, other: "Item") -> None:
        for f in ("name", "brand", "category", "shots", "duration", "video", "description"):
            if not getattr(self, f) and getattr(other, f):
                setattr(self, f, getattr(other, f))
        for f in ("upcs", "case_upcs"):
            for code in getattr(other, f):
                if code not in getattr(self, f):
                    getattr(self, f).append(code)

def _sheets(path: Path):
    if path.suffix.lower() == ".xls":
        import xlrd
        book = xlrd.open_workbook(str(path))
        for sheet in book.sheets():
            yield sheet.name, [[sheet.cell_value(r, c) for c in range(sheet.ncols)] for r in range(sheet.nrows)]
    else:
        import openpyxl
        book = openpyxl.load_workbook(str(path), data_only=True)
        for ws in book.worksheets:
            rows = []
            for row in ws.iter_rows(max_col=min(ws.max_column, 60)):  # some sheets claim 16,000 columns
                values = []
                for cell in row:
                    value = cell.value
                    # "Web" / "Video" cells that hide their link: use the link itself
                    target = cell.hyperlink.target if cell.hyperlink is not None else None
                    if target and not str(value or "").startswith("http"):
                        value = target
                    values.append(value)
                rows.append(values)
            yield ws.title, rows

def _text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, float):
        return str(int(value)) if value.is_integer() else str(value)
    return re.sub(r"\s+", " ", str(value)).strip()

def _columns(header: list, sheet: str = "") -> dict[str, list[int]] | None:
    """Maps meanings to column positions, or None if this row isn't a header."""
    cols: dict[str, list[int]] = {}
    norms = [_norm(c) for c in header]
    if "prodcutname" in norms and "producttype" in norms:
        # TX stock list: labels sit one column off (item numbers under "Product Type")
        return {"item": [norms.index("producttype")], "category": [norms.index("description")],
                "name1": [norms.index("prodcutname")]}
    for i, cell in enumerate(header):
        h = _norm(cell)
        raw = str(cell or "").lower()
        if not h or re.search(r"basis|source|notes|shownon", h):
            continue  # audit-trail columns about another column ("UPC Basis", "SKU Source")
        if i == 0 and sheet and h == _norm(sheet) and sheet.upper() in SHEET_BRANDS:
            cols.setdefault("item", []).append(i)
        elif h == "itemcode" or h.startswith("item#inimage"):
            cols.setdefault("alt", []).append(i)
        elif h in ITEM or re.fullmatch(r"items?(no|number|#)\.?", h):
            cols.setdefault("item", []).append(i)
        elif h in NAME_FIRST:
            cols.setdefault("name1", []).append(i)
        elif h in NAME_SECOND:
            cols.setdefault("name2", []).append(i)
        elif "gtin" in h or "casecode" in h:
            cols.setdefault("case_upc", []).append(i)
        elif "upc" in h or "barcode" in h or "ean" == h:
            cols.setdefault("case_upc" if ("carton" in h or "case" in h) else "upc", []).append(i)
        elif "youtube" in h or "video" in h or h == "link":
            cols.setdefault("video", []).append(i)
        elif h in CATEGORY:
            cols.setdefault("category", []).append(i)
        elif h in SHOTS:
            cols.setdefault("shots", []).append(i)
        elif "duration" in h:
            cols.setdefault("duration", []).append(i)
        elif "effect" in h and "description" in h:
            cols.setdefault("effects", []).append(i)
        elif h in BRAND:
            cols.setdefault("brand", []).append(i)
        elif any(w in raw for w in SKIP_WORDS):
            continue
    if "item" not in cols and ({"name1", "name2"} & cols.keys()) and not norms[0] and "name1" in cols:
        cols["item"] = [0]  # an unlabelled first column of item numbers (Black Cat videos sheet)
    if "item" not in cols or not ({"name1", "name2"} & cols.keys()):
        return None
    return cols

_DIGIT_RUN = re.compile(r"\d+(?:[ \-]\d+)*")

def _gtins(text: str) -> list[str]:
    """Retail barcodes in a cell, however they're spaced ("875 330 08430 9"). Groups of
    digits are joined left to right until they form a code with a valid check digit, so two
    spaced codes side by side come apart instead of running together."""
    found: list[str] = []
    for run in _DIGIT_RUN.findall(text or ""):
        groups = re.split(r"[ \-]", run)
        start = 0
        while start < len(groups):
            joined, hit = "", None
            for end in range(start, len(groups)):
                joined += groups[end]
                if len(joined) > 14:
                    break
                code = normalize_gtin(joined) if len(joined) >= 12 else ""
                if code:
                    hit = (code, end)
                    break
            if hit:
                if hit[0] not in found:
                    found.append(hit[0])
                start = hit[1] + 1
            else:
                start += 1
    return found

def _title(name: str) -> str:
    """Supplier lists shout in capitals; products read better in title case."""
    if not name or not name.isupper():
        return name
    words = []
    for w in name.lower().split(" "):
        words.append(w if re.fullmatch(r"\d+[a-z']*s?|[a-z]?\d.*", w) else w[:1].upper() + w[1:])
    out = " ".join(words)
    return re.sub(r"\b(Ii|Iii|Iv|Usa|Ufo|Tnt|Rgb|Diy|Icu|Usa)\b", lambda m: m.group(1).upper(), out)

def _video(text: str) -> str:
    m = re.search(r"https?://[^\s,;]+", text or "")
    if not m:
        return ""
    url = m.group(0)
    return url if re.search(r"youtu\.?be|vimeo|dropbox|wistia", url, re.I) else ""

def file_brand(path: Path) -> str:
    stem = path.name.lower()
    return next((b for pattern, b in FILE_BRANDS if re.search(pattern, stem)), "")

def parse_pricelist(path: Path, brand: str = "", source: str = "") -> list[Item]:
    """Every product in a supplier's workbook, one Item per item number."""
    default_brand = brand or file_brand(path)
    items: dict[str, Item] = {}
    order: list[str] = []
    for sheet, rows in _sheets(path):
        cols = None
        labelled: set[int] = set()
        current_brand, section = SHEET_BRANDS.get(sheet.strip().upper(), default_brand), ""
        for row in rows:
            cells = [_text(v) for v in row]
            if cols is None:
                cols = _columns(row, sheet) if any(cells) else None
                labelled = {i for i, c in enumerate(cells) if c} if cols else set()
                continue
            filled = [c for c in cells if c]
            if not filled:
                continue
            get = lambda key, n=0: cells[cols[key][n]] if key in cols and len(cols[key]) > n and cols[key][n] < len(cells) else ""
            sku = get("item")
            if len(filled) == 1 and not sku.strip() or (len(filled) <= 2 and not get("name1") and not get("name2")):
                label = filled[0]
                hit = next((b for pattern, b in SECTION_BRANDS if re.search(pattern, label, re.I)), "")
                if hit:
                    current_brand = hit
                elif not re.search(r"new items|price|total|note|discontinued", label, re.I) and len(label) < 40:
                    section = _title(label)
                continue
            if _columns(row, sheet):  # a repeated header row
                continue
            sku = re.sub(r"\s+", "", sku).upper()
            if not re.fullmatch(r"[A-Z0-9][A-Z0-9\-/.]{1,19}", sku) or sku in ("NO", "ITEM"):
                continue
            if re.fullmatch(r"\d{1,3}", sku) and not get("name1"):
                continue  # a running number column mistaken for item numbers
            name = get("name1") or get("name2")
            if not name or len(name) < 2:
                continue
            if len(name) > 200 or re.search(r"(?i)invoice amount|exchange rate|payment|deposit|terms and|inspection process", name):
                continue  # the list's payment terms, not a product
            code = get("brand")
            row_brand = (BRAND_CODES.get(code.lower(), "") if code and len(code) <= 6 else code) if code else current_brand
            if code and not row_brand:
                row_brand = ""
            for pattern, b in SKU_BRANDS:
                if re.match(pattern, re.sub(r"\s+", "", sku).upper()) and row_brand.startswith("Raccoon"):
                    row_brand = b
            prefix = re.match(r"(WC|BMR|BP)\s+(.+)", name)
            if prefix and not row_brand:
                row_brand, name = NAME_PREFIX_BRANDS[prefix.group(1)], prefix.group(2)
            alt = re.sub(r"\s+", "", get("alt")).upper()
            # "Freedom Bombs(6''long Canister Shells 24-pack)": the brackets are a description
            paren = re.match(r"(.{3,}?)\s*\((.{16,})\)?\s*$", name)
            extra = ""
            if paren:
                name, extra = paren.group(1).strip(), paren.group(2).strip().rstrip(")")
            description = get("effects") or (get("name2") if get("name1") else get("name2", 1))
            # a barcode column often spills into an unlabelled neighbour (Miracle: box and unit);
            # cells are kept apart so their digits never run together
            upc_cells = [cells[i] for i in cols.get("upc", []) if i < len(cells)]
            upc_cells += [cells[i + 1] for i in cols.get("upc", []) if i + 1 < len(cells) and i + 1 not in labelled]
            upc_text = " | ".join(upc_cells)
            case_text = " | ".join(cells[i] for i in cols.get("case_upc", []) if i < len(cells))
            video = next((v for v in (_video(cells[i]) for i in cols.get("video", []) if i < len(cells)) if v), "")
            item = Item(
                sku=sku, name=_title(name), brand=row_brand,
                upcs=_gtins(upc_text), case_upcs=[c for c in _gtins(case_text)],
                category=_title(get("category")) or section, shots=get("shots"),
                duration=get("duration"), video=video,
                description=(description if description != name else "") or _title(extra), source=source or path.name,
            )
            # a real supplier code has letters and digits; "None", "N/A", "TBD" are placeholders
            if (alt and alt != sku and not alt.isdigit() and re.search(r"\d", alt)
                    and alt not in ("NONE", "N/A", "NA", "TBD") and len(alt) >= 3):
                item.alt = alt  # the supplier's own code next to the distributor's (CES100)
            key = f"{item.brand}|{sku}"
            if key in items:
                items[key].absorb(item)
            else:
                # a second sheet may name the brand differently; match on the item number alone
                twin = next((k for k in order if k.endswith(f"|{sku}")), None)
                if twin:
                    items[twin].absorb(item)
                else:
                    items[key] = item
                    order.append(key)
        # header search starts over on the next sheet
    for item in items.values():
        item.case_upcs = [c for c in item.case_upcs if c not in item.upcs]
    return [items[k] for k in order]


def source_label(path: Path) -> str:
    """A stable label for where a product came from: supplier and year, never the file
    name itself (files are often named after the customer they were sent to)."""
    stem = re.sub(r"^[0-9a-f]{8}-", "", path.name)  # upload prefixes
    year = (re.findall(r"20\d\d", stem) or [""])[-1]
    brand = file_brand(path)
    if brand:
        base = re.sub(r"\s+fireworks$|\s+pyrotechnics$", "", brand.lower())
    elif re.search(r"tx_spring", stem, re.I):
        base = "winco-tx-spring"
    elif re.search(r"tx_inventory", stem, re.I):
        base = "tx-inventory"
    elif re.search(r"^far_", stem, re.I):
        base = "far"
    else:
        base = re.sub(r"[^a-z0-9]+", "-", Path(stem).stem.lower()).strip("-")[:30]
    return "pricelist-" + re.sub(r"[^a-z0-9]+", "-", base).strip("-") + (f"-{year}" if year else "")


MASTER_HEADERS = ["Brand", "Item number", "Product", "Barcode (item)", "Barcode (case)", "Category",
                  "Shots", "Duration", "Demo video", "Description", "Supplier code", "Sources"]


def combine(lists: list[list[Item]]) -> list[Item]:
    """One entry per product across several lists: same brand and item number, or a shared
    barcode, is the same product."""
    out: dict[str, Item] = {}
    by_code: dict[str, str] = {}
    for items in lists:
        for item in items:
            key = f"{item.brand.lower()}|{item.sku}"
            twin = key if key in out else next((by_code[c] for c in item.upcs if c in by_code), None)
            if twin:
                current = out[twin]
                current.absorb(item)
                if item.source not in current.source.split("; "):
                    current.source += "; " + item.source
                if not current.alt and item.alt:
                    current.alt = item.alt
            else:
                out[key] = Item(**{k: (list(v) if isinstance(v, list) else v) for k, v in item.__dict__.items()})
                twin = key
            for c in out[twin].upcs:
                by_code.setdefault(c, twin)
    return sorted(out.values(), key=lambda i: (i.brand or "~", i.sku))


def write_master(items: list[Item], path: Path) -> None:
    """The master spreadsheet: one row per product, barcodes as text so Excel keeps them."""
    import openpyxl
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    book = openpyxl.Workbook()
    sheet = book.active
    sheet.title = "Products"
    sheet.append(MASTER_HEADERS)
    for item in items:
        sheet.append([item.brand, item.sku, item.name, ", ".join(item.upcs), ", ".join(item.case_upcs),
                      item.category, item.shots, item.duration, item.video, item.description, item.alt, item.source])
    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1C1C1E")
    for row in sheet.iter_rows(min_row=2):
        for cell in row:
            cell.number_format = "@"
        if row[8].value:
            row[8].hyperlink = row[8].value
            row[8].font = Font(color="0563C1", underline="single")
    for i, width in enumerate([22, 14, 38, 30, 30, 24, 8, 10, 44, 60, 14, 40], start=1):
        sheet.column_dimensions[get_column_letter(i)].width = width
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions

    summary = book.create_sheet("Summary")
    summary.append(["Brand", "Products", "With item barcode", "With case barcode", "With demo video"])
    brands: dict[str, list[Item]] = {}
    for item in items:
        brands.setdefault(item.brand or "(no brand)", []).append(item)
    for brand, group in sorted(brands.items(), key=lambda kv: -len(kv[1])):
        summary.append([brand, len(group), sum(1 for i in group if i.upcs),
                        sum(1 for i in group if i.case_upcs), sum(1 for i in group if i.video)])
    summary.append(["All", len(items), sum(1 for i in items if i.upcs), sum(1 for i in items if i.case_upcs),
                    sum(1 for i in items if i.video)])
    for cell in summary[1]:
        cell.font = Font(bold=True)
    summary.column_dimensions["A"].width = 28
    for col in "BCDE":
        summary.column_dimensions[col].width = 18
    for row in summary.iter_rows():
        for cell in row[1:]:
            cell.alignment = Alignment(horizontal="right")
    book.save(str(path))
