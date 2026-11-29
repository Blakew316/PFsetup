"""Command line for PF Fireworks drives.

    pf-fireworks build products.xlsx E:\\          build a drive from a spreadsheet
    pf-fireworks add 071234567890 "Dragon Fury" URL E:\\   add or replace one product
    pf-fireworks check E:\\                         check a finished drive
    pf-fireworks fix E:\\                           convert loose videos to TV-safe MP4
    pf-fireworks template products.csv              write a blank spreadsheet to fill in
    pf-fireworks find-videos inventory.xlsx         find demo videos, SKUs and brands by name
    pf-fireworks link products.csv                  scan boxes to attach their barcodes
    pf-fireworks import-receipt order.txt           turn supplier order text into products.csv
"""

from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

from . import LIBRARY_DIR, VIDEOS_DIR, __version__
from .build import build, library_dir
from .catalog import Store
from .media import MediaError, make_tv_safe, require_ffmpeg, yt_dlp_command
from .naming import parse_stem
from .sheet import ProductRow, read_sheet
from .validate import validate

TEMPLATE_HEADER = "code,name,video_url,brand,category,shots,price,start,end,effects,description\n"
TEMPLATE_EXAMPLE = (
    '071234567890,Dragon Fury,https://www.youtube.com/watch?v=VIDEO_ID,Example Brand,500g Cake,36,$89.99,0:05,0:50,'
    '"gold crackle, red peony",Huge finale with crackling gold willows\n'
)


def _print_report(report) -> int:
    print()
    print(f"Drive folder: {report.library}")
    print(f"  added {report.count('added')}, updated {report.count('updated')}, "
          f"unchanged {report.count('unchanged')}, problems {len(report.failed)}")
    if report.failed:
        print("\nThese products need attention (everything else is done):")
        for outcome in sorted(report.failed, key=lambda o: o.row.row):
            print(f"  row {outcome.row.row}: {outcome.row.name or '(no name)'} — {outcome.message}")
    if report.orphans and not report.pruned:
        print(f"\n{len(report.orphans)} video(s) on the drive aren't in this spreadsheet. "
              "The TV still plays them by the barcode in their file name. Use --prune to delete them.")
    for path in report.pruned:
        print(f"  deleted {path.name}")
    return 1 if report.failed else 0


def cmd_build(args) -> int:
    require_ffmpeg()
    yt_dlp_command()
    sheet = read_sheet(args.sheet)
    if sheet.missing_columns:
        print(f"The spreadsheet needs these columns: {', '.join(sheet.missing_columns)}.\n"
              f"Run 'pf-fireworks template products.csv' to see the expected layout.", file=sys.stderr)
        return 2
    if sheet.unknown_columns:
        print(f"Ignoring columns: {', '.join(sheet.unknown_columns)}")
    print(f"{len(sheet.rows)} products in {Path(args.sheet).name} ({len(sheet.bad)} with problems)\n")
    if args.dry_run:
        for row in sheet.bad:
            print(f"  row {row.row}: {row.name or '(no name)'} — {'; '.join(row.problems)}")
        return 1 if sheet.bad else 0
    store = Store(name=args.store_name, tagline=args.tagline) if args.store_name else None
    report = build(
        sheet.rows, Path(args.drive), sheet_dir=Path(args.sheet).resolve().parent, store=store,
        jobs=args.jobs, prune=args.prune, keep_downloads=args.keep_downloads,
    )
    return _print_report(report)


def cmd_add(args) -> int:
    require_ffmpeg()
    row = ProductRow(row=1, codes=[c.strip() for c in args.codes.split(",") if c.strip()],
                     name=args.name.strip(), source=args.url.strip(),
                     brand=args.brand or "", category=args.category or "", price=args.price or "",
                     shots=args.shots)
    if not row.keys:
        row.problems.append("no usable product code")
    report = build([row], Path(args.drive), jobs=1)
    return _print_report(report)


def cmd_check(args) -> int:
    library = library_dir(Path(args.drive))
    result = validate(library, deep=shutil.which("ffprobe") is not None)
    print(f"{library}: {result.products} products in the catalog, {result.loose_videos} extra videos named by barcode")
    for error in result.errors:
        print(f"  ✗ {error}")
    for warning in result.warnings:
        print(f"  ! {warning}")
    if result.ok:
        print("Drive is ready. Plug it into the TV box.")
    return 0 if result.ok else 1


def cmd_fix(args) -> int:
    """Convert loose (non-catalog) videos that aren't TV-safe MP4 files."""
    require_ffmpeg()
    videos = library_dir(Path(args.drive)) / VIDEOS_DIR
    failures = 0
    for video in sorted(videos.iterdir()):
        if video.suffix.lower() not in (".mkv", ".webm", ".mov", ".m4v", ".mp4") or video.name.startswith("."):
            continue
        if parse_stem(video.stem) is None:
            continue
        target = video.with_suffix(".mp4")
        try:
            from .media import probe
            if video.suffix.lower() == ".mp4" and probe(video).tv_safe:
                continue
            print(f"  ⚙ {video.name}")
            temp = video.with_name(video.stem + ".fixed.mp4")
            make_tv_safe(video, temp)
            video.unlink()
            temp.replace(target)
        except MediaError as error:
            failures += 1
            print(f"  ✗ {video.name}: {error}")
    print("Done." if not failures else f"{failures} video(s) could not be converted.")
    return 1 if failures else 0


def cmd_template(args) -> int:
    path = Path(args.path)
    if path.exists() and not args.force:
        print(f"{path} already exists (use --force to overwrite)", file=sys.stderr)
        return 2
    path.write_text(TEMPLATE_HEADER + TEMPLATE_EXAMPLE, encoding="utf-8")
    print(f"Wrote {path}. Fill in one row per product, then run: pf-fireworks build {path} <drive>")
    return 0


def _default_out(sheet: str, suffix: str) -> Path:
    path = Path(sheet)
    return path.with_name(f"{path.stem}{suffix}.csv")


def cmd_find_videos(args) -> int:
    from concurrent.futures import ThreadPoolExecutor

    from .inventory import write_products
    from .lookup import lookup
    from .productdb import ProductDB, Record

    yt_dlp_command()
    sheet = read_sheet(args.sheet)
    if "name" in sheet.missing_columns:
        print("The list needs a product name column.", file=sys.stderr)
        return 2
    db = ProductDB.load(args.db)
    rows = [r for r in sheet.rows if r.name]
    extra: dict[int, dict] = {}

    def work(row):
        if row.source and not args.redo:
            return row, {"match": "yours"}, None
        record = db.find(code=row.codes[0] if row.codes else "", sku=row.sku, name=row.name, brand=row.brand)
        if record and record.video_url and record.confidence in ("verified", "high") and not args.redo:
            return row, {"match": f"{record.confidence} (database)", "video_title": record.video_title,
                         "video_channel": record.video_channel}, record
        result = lookup(row.name, sku=row.sku or (record.sku if record else ""),
                        brand=row.brand or (record.brand if record else ""), category=row.category)
        info = {"match": result.confidence}
        if result.best:
            info.update(video_title=result.best.title, video_channel=result.best.channel)
            for i, alt in enumerate(result.alternates[:2], start=1):
                info[f"alternate_{i}"] = alt.url
        return row, info, result

    print(f"Looking up {len(rows)} products (this takes a few seconds each)...\n")
    with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
        for row, info, found in pool.map(work, rows):
            if isinstance(found, Record):
                row.source = row.source or found.video_url
                row.sku = row.sku or found.sku
                row.brand = row.brand or found.brand
                if not row.codes:
                    row.codes = list(found.upcs)
            elif found is not None:
                if found.best and found.confidence != "none":
                    row.source = found.best.url
                row.sku = row.sku or found.sku
                row.brand = row.brand or found.brand
                if found.best and found.confidence in ("high", "medium"):
                    db.upsert(Record(name=row.name, brand=row.brand, sku=row.sku, upcs=list(row.codes),
                                     category=row.category, video_url=found.best.url,
                                     video_title=found.best.title, video_channel=found.best.channel,
                                     confidence=found.confidence))
            extra[row.row] = info
            mark = {"high": "✓", "verified": "✓", "medium": "~", "low": "?", "none": "✗"}
            print(f"  {mark.get(info['match'].split()[0], '•')} {row.name:<34} {info['match']:<18} "
                  f"{(info.get('video_title') or '')[:60]}")

    out = Path(args.output) if args.output else _default_out(args.sheet, "-videos")
    write_products(rows, out, extra)
    db.save()
    counts = {}
    for info in extra.values():
        counts[info["match"].split()[0]] = counts.get(info["match"].split()[0], 0) + 1
    print(f"\nWrote {out}")
    print("  " + ", ".join(f"{v} {k}" for k, v in sorted(counts.items())))
    print("Open it and check rows marked medium / low / none before building the drive.")
    return 0


def cmd_link(args) -> int:
    """Walk the shelves: scan a box, pick the product, its barcode is saved."""
    from .barcode import match_key
    from .inventory import write_products
    from .productdb import ProductDB, Record, name_key

    sheet = read_sheet(args.sheet)
    rows = [r for r in sheet.rows if r.name]
    db = ProductDB.load(args.db)
    path = Path(args.sheet) if Path(args.sheet).suffix.lower() == ".csv" else _default_out(args.sheet, "-linked")
    print("Scan a box with the barcode scanner (or type the code). Type q to finish.\n")
    while True:
        try:
            code = input("Scan > ").strip()
        except EOFError:
            break
        if code.lower() in ("q", "quit", "exit"):
            break
        key = match_key(code)
        if not key:
            continue
        owner = next((r for r in rows if key in r.keys), None)
        if owner:
            print(f"  Already linked to {owner.name}.\n")
            continue
        known = db.by_code(code)
        choices = []
        if known:
            choices = [r for r in rows if name_key(r.name) in {name_key(n) for n in known.names()}]
            if choices:
                print(f"  The PF database knows this box: {known.name} ({known.brand or 'unknown brand'})")
        if not choices:
            text = input("  Not linked yet. Type part of the product name: ").strip()
            needle = name_key(text)
            choices = [r for r in rows if needle and needle in name_key(r.name)]
            if not choices:
                import difflib
                names = {name_key(r.name): r for r in rows}
                close = difflib.get_close_matches(needle, list(names), n=6, cutoff=0.5)
                choices = [names[c] for c in close]
        if not choices:
            print("  No product with that name in the list. Skipped.\n")
            continue
        for number, row in enumerate(choices[:9], start=1):
            print(f"    {number}. {row.name}  {('(' + row.category + ')') if row.category else ''}")
        pick = input("  Which one? (number, Enter to skip) ").strip()
        if not pick.isdigit() or not 1 <= int(pick) <= len(choices[:9]):
            print("  Skipped.\n")
            continue
        row = choices[int(pick) - 1]
        row.codes.append(code)
        record = db.find(sku=row.sku, name=row.name, brand=row.brand) or db.upsert(
            Record(name=row.name, brand=row.brand, sku=row.sku, category=row.category))
        db.learn_code(record, code)
        write_products(rows, path)  # save after every scan
        db.save()
        print(f"  ✓ {code} → {row.name}\n")
    print(f"Saved to {path}")
    return 0


def cmd_import_receipt(args) -> int:
    from .inventory import parse_receipt, write_products

    text = Path(args.receipt).read_text(encoding="utf-8", errors="replace")
    if Path(args.receipt).suffix.lower() == ".pdf":
        import subprocess
        result = subprocess.run(["pdftotext", "-layout", args.receipt, "-"], capture_output=True, text=True)
        text = result.stdout
    rows = parse_receipt(text)
    if not rows:
        print("No products found. The text needs a product name line followed by 'SKU : ...'.", file=sys.stderr)
        return 1
    out = Path(args.output) if args.output else _default_out(args.receipt, "-products")
    write_products(rows, out)
    for row in rows:
        print(f"  {row.sku:<12} {row.name}")
    print(f"\nWrote {len(rows)} products to {out}. Next: pf-fireworks find-videos {out}")
    return 0


INSTALL_DIR = "install"
SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "tv-install"
INSTALL_README = """PF Fireworks - TV app installer
================================

This folder lets you (or your PF Fireworks installer) put the PF Fireworks app
on a Google TV / Android TV box from a computer on the same Wi-Fi.

1. On the TV box, once:
   Settings > System > About > select "Android TV OS build" 7 times
   Settings > System > Developer options > turn on Network debugging (or USB debugging)
   Write down the box's IP address (Settings > Network & Internet > your Wi-Fi).

2. On the computer:
   Windows: double-click install-on-tv.bat
   Mac:     double-click install-on-tv.command

3. Accept the "Allow debugging?" prompt on the TV.

The app installs, gets permission to start with the box, and opens. The TV then
shows a pairing code: scan it with the store phone to use the phone as a scanner.

The TV box cannot run this by itself from the USB drive: Android does not
auto-run programs from drives.
"""


def cmd_installer(args) -> int:
    apk = Path(args.apk)
    if not apk.exists():
        print(f"{apk} not found. Build it with: cd android && ./gradlew assembleRelease", file=sys.stderr)
        return 2
    target = library_dir(Path(args.drive)) / INSTALL_DIR
    target.mkdir(parents=True, exist_ok=True)
    for old in target.glob("PF-Fireworks*.apk"):
        old.unlink()
    shutil.copy2(apk, target / "PF-Fireworks.apk")
    for name in ("install-on-tv.bat", "install-on-tv.command", "install-on-tv.sh"):
        source = SCRIPTS_DIR / name
        if source.exists():
            shutil.copy2(source, target / name)
            (target / name).chmod(0o755)
    (target / "READ ME FIRST.txt").write_text(INSTALL_README, encoding="utf-8")
    print(f"Installer copied to {target}")
    return 0


def cmd_export_web(args) -> int:
    """Write the product database as compact JSON for the website's Upload page."""
    import json
    import re

    from .productdb import ProductDB

    db = ProductDB.load(args.db)
    out = []
    for r in db.records:
        video = re.search(r"(?:v=|youtu\.be/)([\w-]{11})", r.video_url or "")
        good = r.confidence in ("verified", "high", "medium")
        item = {"n": r.name, "a": r.aliases, "s": r.sku, "u": r.upcs, "b": r.brand, "c": r.category,
                "v": video.group(1) if video and good else "",
                # Direct video files (e.g. TNT's own MP4 previews) that aren't on YouTube.
                "w": r.video_url if r.video_url and not video and good else "",
                "q": r.confidence if (r.video_url and good) else ""}
        out.append({k: v for k, v in item.items() if v not in ("", [], None)})
    Path(args.output).write_text(json.dumps({"version": 1, "products": out}, separators=(",", ":")), encoding="utf-8")
    print(f"Wrote {len(out)} products to {args.output}")
    return 0


def cmd_import_list(args) -> int:
    """Merge a state permissible-fireworks list (PDF or its text) into the product database."""
    import subprocess

    from .productdb import ProductDB
    from .sources import parse_approved_list, parse_permissible_list

    path = Path(args.file)
    if path.suffix.lower() == ".pdf":
        text = subprocess.run(["pdftotext", "-layout", str(path), "-"], capture_output=True, text=True, check=True).stdout
    else:
        text = path.read_text(encoding="utf-8", errors="replace")
    db = ProductDB.load(args.db)
    before = len(db.records)
    if args.format == "dc":
        # Wholesaler / name / product no. lists: merged with the item-number and name guards.
        return _merge_web_records(db, parse_approved_list(text, args.source), args.source)
    records = parse_permissible_list(text, args.source)
    for record in records:
        db.merge_strict(record)
    db.save()
    print(f"{len(records)} products read; {len(db.records) - before} new, the rest merged into existing entries.")
    return 0


def cmd_import_tnt(args) -> int:
    """Read UPCs and demo videos from TNT Fireworks product pages into the database."""
    from .productdb import ProductDB
    from .sources import crawl_tnt, tnt_record

    db = ProductDB.load(args.db)
    count = 0
    for product in crawl_tnt(limit=args.limit, delay=args.delay):
        db.merge_strict(tnt_record(product))
        count += 1
        if count % 25 == 0:
            db.save()  # keep progress if the crawl is interrupted
    db.save()
    print(f"{count} TNT products with UPCs merged into the database.")
    return 0


def cmd_import_maker(args) -> int:
    """Merge a manufacturer product table (TSV) into the database."""
    from .productdb import ProductDB
    from .sources import parse_product_table

    db = ProductDB.load(args.db)
    before = len(db.records)
    records = []
    for path in args.files:
        records += parse_product_table(Path(path).read_text(encoding="utf-8"), args.brand, args.source)
    for record in records:
        db.merge_strict(record)
    db.save()
    print(f"{len(records)} {args.brand} products read; {len(db.records) - before} new, the rest merged.")
    return 0


def _merge_web_records(db, records, label: str) -> int:
    """Merge imported records with the guards in ``merge_checked`` and print what happened."""
    before, conflicts = len(db.records), []
    upcs_before = sum(len(r.upcs) for r in db.records)
    for record in records:
        db.merge_checked(record, conflicts)
    db.save()
    print(f"{len(records)} {label} products read ({sum(1 for r in records if r.upcs)} with barcodes, "
          f"{sum(1 for r in records if r.video_url)} with videos); {len(db.records) - before} new, the rest merged; "
          f"{sum(len(r.upcs) for r in db.records) - upcs_before} codes added.")
    for note in conflicts:
        print(f"  ! barcode conflict, left out: {note}")
    return 0


def cmd_import_shopify(args) -> int:
    """Read a Shopify store's public catalogue (item numbers, barcodes, demo videos)."""
    from .productdb import ProductDB
    from .sources import Blocked, PoliteFetcher, crawl_shopify

    db = ProductDB.load(args.db)
    try:
        records = crawl_shopify(args.store, args.source, PoliteFetcher(delay=args.delay, cache_dir=args.cache),
                                details=not args.no_details, limit=args.limit)
    except Blocked as error:
        print(f"Stopped: {error}. Don't retry this site.", file=sys.stderr)
        return 1
    return _merge_web_records(db, records, args.source)


def cmd_import_woo(args) -> int:
    """Read a maker's WooCommerce catalogue (item numbers, categories, demo videos)."""
    from .productdb import ProductDB
    from .sources import Blocked, PoliteFetcher, crawl_woocommerce

    db = ProductDB.load(args.db)
    try:
        records = crawl_woocommerce(args.site, args.brand, args.source, PoliteFetcher(delay=args.delay, cache_dir=args.cache),
                                    pages=not args.no_pages, limit=args.limit)
    except Blocked as error:
        print(f"Stopped: {error}. Don't retry this site.", file=sys.stderr)
        return 1
    return _merge_web_records(db, records, args.source)


def cmd_import_catalog(args) -> int:
    """Merge a printed catalogue PDF that lists '<item> • UPC : <code>' under each product."""
    import subprocess

    from .productdb import ProductDB
    from .sources import parse_upc_catalog

    records = []
    for path in args.files:
        if Path(path).suffix.lower() == ".pdf":
            text = subprocess.run(["pdftotext", "-bbox-layout", str(path), "-"], capture_output=True,
                                  text=True, check=True).stdout
        else:
            text = Path(path).read_text(encoding="utf-8")
        records += parse_upc_catalog(text, args.brand, args.source)
    return _merge_web_records(ProductDB.load(args.db), records, args.source)


def cmd_import_pricelist(args) -> int:
    """Merge supplier price lists (XLSX/XLS): item numbers, barcodes, categories and demo videos.
    Prices are never read."""
    from .pricelist import combine, parse_pricelist, source_label, write_master
    from .productdb import ProductDB, Record

    lists = []
    for path in map(Path, args.files):
        items = parse_pricelist(path, brand=args.brand or "", source=source_label(path))
        print(f"  {source_label(path)}: {len(items)} products, {sum(1 for i in items if i.upcs)} with barcodes, "
              f"{sum(1 for i in items if i.video)} with videos")
        lists.append(items)
    items = combine(lists)
    if args.master:
        write_master(items, Path(args.master))
        print(f"Master spreadsheet: {args.master} ({len(items)} products)")
    if args.no_db:
        return 0
    records = []
    for item in items:
        video = item.video if re.search(r"youtu\.?be|vimeo|dropbox|wistia", item.video or "", re.I) else ""
        # case barcodes and the supplier's own code (e.g. CES100) identify the product too
        codes = item.upcs + item.case_upcs + ([item.alt] if item.alt else [])
        records.append(Record(name=item.name, brand=item.brand, sku=item.sku, upcs=codes,
                              category=item.category, video_url=video, confidence="verified" if video else "",
                              sources=sorted(set(item.source.split("; ")))))
    return _merge_web_records(ProductDB.load(args.db), records, "price list")


def cmd_import_links(args) -> int:
    """Merge barcodes that staff linked on the phone (pf-linked-barcodes.csv) into the database."""
    import csv as _csv

    from .barcode import match_key
    from .productdb import ProductDB, Record

    db = ProductDB.load(args.db)
    added = conflicts = 0
    for path in args.files:
        with open(path, encoding="utf-8-sig", newline="") as handle:
            for row in _csv.DictReader(handle):
                upc, name = (row.get("upc") or "").strip(), (row.get("name") or "").strip()
                if not match_key(upc) or not name:
                    continue
                owner = db.by_code(upc)
                if owner and owner.name.lower() != name.lower() and name.lower() not in (a.lower() for a in owner.aliases):
                    conflicts += 1
                    print(f"  ! {upc} is already {owner.name!r}; a store linked it to {name!r}. Kept the existing entry.")
                    continue
                record = db.by_name(name, row.get("brand", "")) or db.upsert(
                    Record(name=name, brand=row.get("brand", ""), category=row.get("category", "")))
                if db.learn_code(record, upc):
                    added += 1
                if "scan" not in record.sources:
                    record.sources.append("scan")
    db.save()
    print(f"{added} new barcodes learned" + (f", {conflicts} conflicts to review" if conflicts else ""))
    return 0


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="pf-fireworks", description="Build PF Fireworks demo drives.")
    p.add_argument("--version", action="version", version=f"pf-fireworks {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    b = sub.add_parser("build", help="build or update a drive from a spreadsheet")
    b.add_argument("sheet", help="products spreadsheet (.csv or .xlsx)")
    b.add_argument("drive", help=f"the USB drive (or its {LIBRARY_DIR} folder)")
    b.add_argument("--jobs", type=int, default=3, help="videos to download at once (default 3)")
    b.add_argument("--store-name", help="store name shown on the TV")
    b.add_argument("--tagline", default="Every product. Every demo. On demand.")
    b.add_argument("--prune", action="store_true", help="delete videos that aren't in the spreadsheet")
    b.add_argument("--keep-downloads", action="store_true", help="keep original downloads in .pf-cache")
    b.add_argument("--dry-run", action="store_true", help="only check the spreadsheet")
    b.set_defaults(func=cmd_build)

    a = sub.add_parser("add", help="add or replace one product")
    a.add_argument("codes", help="barcode (several: separate with commas)")
    a.add_argument("name", help="product name, in quotes")
    a.add_argument("url", help="video link")
    a.add_argument("drive", help="the USB drive")
    a.add_argument("--brand"); a.add_argument("--category"); a.add_argument("--price")
    a.add_argument("--shots", type=int)
    a.set_defaults(func=cmd_add)

    c = sub.add_parser("check", help="check a finished drive")
    c.add_argument("drive")
    c.set_defaults(func=cmd_check)

    f = sub.add_parser("fix", help="convert loose videos to TV-safe MP4")
    f.add_argument("drive")
    f.set_defaults(func=cmd_fix)

    fv = sub.add_parser("find-videos", help="find demo videos, SKUs and brands from product names")
    fv.add_argument("sheet", help="product or inventory list (.csv or .xlsx)")
    fv.add_argument("-o", "--output", help="where to write the result (default: <list>-videos.csv)")
    fv.add_argument("--jobs", type=int, default=4, help="searches at once (default 4)")
    fv.add_argument("--redo", action="store_true", help="search again even for rows that have a video")
    fv.add_argument("--db", help="product database file (default: the one shipped with the tool)")
    fv.set_defaults(func=cmd_find_videos)

    ln = sub.add_parser("link", help="scan boxes to attach their barcodes to products")
    ln.add_argument("sheet", help="products.csv")
    ln.add_argument("--db", help="product database file")
    ln.set_defaults(func=cmd_link)

    ir = sub.add_parser("import-receipt", help="turn supplier order text or PDF into products.csv")
    ir.add_argument("receipt", help=".txt or .pdf")
    ir.add_argument("-o", "--output")
    ir.set_defaults(func=cmd_import_receipt)

    inst = sub.add_parser("installer", help="copy the TV app and its install scripts onto the drive")
    inst.add_argument("drive", help="the USB drive")
    inst.add_argument("--apk", required=True, help="the PF Fireworks .apk to put on the drive")
    inst.set_defaults(func=cmd_installer)

    il = sub.add_parser("import-list", help="merge a state permissible-fireworks list into the product database")
    il.add_argument("file", help="the list as PDF or pdftotext output")
    il.add_argument("--source", default="state-list", help="label stored with each entry, e.g. va-2026")
    il.add_argument("--format", choices=["va", "dc"], default="va",
                    help="va: distributor | item | name (Virginia); dc: wholesaler | name | product no. | country (DC)")
    il.add_argument("--db", help="product database file")
    il.set_defaults(func=cmd_import_list)

    it = sub.add_parser("import-tnt", help="read UPCs and demo videos from TNT Fireworks' website")
    it.add_argument("--limit", type=int, help="only the first N product pages")
    it.add_argument("--delay", type=float, default=1.0, help="seconds between page requests (default 1)")
    it.add_argument("--db", help="product database file")
    it.set_defaults(func=cmd_import_tnt)

    mk = sub.add_parser("import-maker", help="merge a manufacturer product table (TSV) into the database")
    mk.add_argument("files", nargs="+")
    mk.add_argument("--brand", required=True)
    mk.add_argument("--source", default="maker-site")
    mk.add_argument("--db", help="product database file")
    mk.set_defaults(func=cmd_import_maker)

    sh = sub.add_parser("import-shopify", help="read a Shopify store's public catalogue into the database "
                        "(check the store's terms first)")
    sh.add_argument("store", help="store address, e.g. https://example-fireworks.com")
    sh.add_argument("--source", required=True, help="label stored with each entry, e.g. flashing-shop")
    sh.add_argument("--delay", type=float, default=1.2, help="seconds between requests (minimum 1)")
    sh.add_argument("--limit", type=int, help="only the first N products")
    sh.add_argument("--no-details", action="store_true", help="listing only: no per-product requests (no barcodes)")
    sh.add_argument("--cache", help="folder (outside the repo) to keep responses in, so re-runs don't refetch")
    sh.add_argument("--db", help="product database file")
    sh.set_defaults(func=cmd_import_shopify)

    wo = sub.add_parser("import-woo", help="read a maker's WooCommerce catalogue into the database "
                        "(check the site's terms first)")
    wo.add_argument("site", help="site address, e.g. https://legendfireworks.com")
    wo.add_argument("--brand", required=True)
    wo.add_argument("--source", required=True, help="label stored with each entry, e.g. legend-site")
    wo.add_argument("--delay", type=float, default=1.2, help="seconds between requests (minimum 1)")
    wo.add_argument("--limit", type=int, help="only the first N products")
    wo.add_argument("--no-pages", action="store_true", help="skip product pages (no demo videos)")
    wo.add_argument("--cache", help="folder (outside the repo) to keep responses in, so re-runs don't refetch")
    wo.add_argument("--db", help="product database file")
    wo.set_defaults(func=cmd_import_woo)

    pl = sub.add_parser("import-pricelist", help="merge supplier price lists (XLSX/XLS): codes, barcodes, videos")
    pl.add_argument("files", nargs="+", help="price list spreadsheets")
    pl.add_argument("--brand", help="brand for every row, when the file doesn't say")
    pl.add_argument("--master", help="also write one combined master spreadsheet here")
    pl.add_argument("--no-db", action="store_true", help="only write the master spreadsheet")
    pl.add_argument("--db", help="product database file")
    pl.set_defaults(func=cmd_import_pricelist)

    ct = sub.add_parser("import-catalog", help="merge a catalogue PDF listing '<item> • UPC : <code>' per product")
    ct.add_argument("files", nargs="+", help="catalogue PDFs (or their pdftotext -bbox-layout output)")
    ct.add_argument("--brand", required=True)
    ct.add_argument("--source", required=True, help="label stored with each entry, e.g. royal-2026")
    ct.add_argument("--db", help="product database file")
    ct.set_defaults(func=cmd_import_catalog)

    lk = sub.add_parser("import-links", help="merge barcodes stores linked on the phone into the database")
    lk.add_argument("files", nargs="+", help="pf-linked-barcodes.csv files exported from the phone app")
    lk.add_argument("--db", help="product database file")
    lk.set_defaults(func=cmd_import_links)

    ew = sub.add_parser("export-web", help="write the product database for the website's Upload page")
    ew.add_argument("output", nargs="?", default="../../web/products.json")
    ew.add_argument("--db", help="product database file")
    ew.set_defaults(func=cmd_export_web)

    t = sub.add_parser("template", help="write a blank product spreadsheet")
    t.add_argument("path", nargs="?", default="products.csv")
    t.add_argument("--force", action="store_true")
    t.set_defaults(func=cmd_template)
    return p


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        return args.func(args)
    except MediaError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\nStopped. Run the same command again to pick up where it left off.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
