"""Turning a product list into a finished PFFireworks folder.

Work is resumable: every finished product is written to the catalog straight
away, and products whose source and trim haven't changed are skipped on the next
run. A merchant can stop halfway (or lose Wi-Fi) and simply run the same command
again.
"""

from __future__ import annotations

import re
import shutil
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from . import LIBRARY_DIR, VIDEOS_DIR
from . import catalog as catalog_io
from .catalog import Catalog, Product, Store
from .media import MediaError, default_runner, download, make_tv_safe, source_fingerprint
from .naming import video_stem
from .sheet import ProductRow

Log = Callable[[str], None]


@dataclass
class Outcome:
    row: ProductRow
    status: str  # "added", "updated", "unchanged", "failed", "skipped"
    message: str = ""


@dataclass
class BuildReport:
    library: Path
    outcomes: list[Outcome] = field(default_factory=list)
    orphans: list[Path] = field(default_factory=list)
    pruned: list[Path] = field(default_factory=list)

    def count(self, status: str) -> int:
        return sum(1 for o in self.outcomes if o.status == status)

    @property
    def failed(self) -> list[Outcome]:
        return [o for o in self.outcomes if o.status in ("failed", "skipped")]


def library_dir(out: Path) -> Path:
    """Accept either the drive root or the PFFireworks folder itself."""
    out = Path(out)
    return out if out.name == LIBRARY_DIR else out / LIBRARY_DIR


def _is_url(source: str) -> bool:
    return bool(re.match(r"^https?://", source, re.I))


def build(
    rows: list[ProductRow],
    out: Path,
    *,
    sheet_dir: Path | None = None,
    store: Store | None = None,
    jobs: int = 3,
    prune: bool = False,
    keep_downloads: bool = False,
    log: Log = print,
    run=default_runner,
    fetch=download,
    convert=make_tv_safe,
) -> BuildReport:
    library = library_dir(out)
    videos = library / VIDEOS_DIR
    videos.mkdir(parents=True, exist_ok=True)
    cache = library.parent / ".pf-cache"
    report = BuildReport(library)

    catalog = catalog_io.load(library)
    if store is not None:
        catalog.store = store
    lock = threading.Lock()

    for row in rows:
        if not row.ok:
            report.outcomes.append(Outcome(row, "skipped", "; ".join(row.problems)))

    def process(row: ProductRow) -> Outcome:
        stem = video_stem(row.all_codes, row.name)
        relative = catalog_io.video_path(stem)
        destination = library / relative
        fingerprint = source_fingerprint(row.source, row.start, row.end)
        with lock:
            previous = next((p for p in catalog.products if set(p.keys) & set(row.keys)), None)

        if previous and previous.fingerprint == fingerprint and (library / previous.video).exists():
            product = _product(row, previous.video, fingerprint, previous.duration)
            with lock:
                catalog.upsert(product)
            if previous.video != relative:
                # Same video, new name: rename instead of downloading again.
                (library / previous.video).replace(destination)
                product.video = relative
            return Outcome(row, "unchanged")

        try:
            if _is_url(row.source):
                log(f"  ↓ {row.name}: downloading")
                source_file = fetch(row.source, cache, fingerprint, run=run)
            else:
                source_file = (sheet_dir or Path.cwd()) / row.source
            log(f"  ⚙ {row.name}: preparing for TV")
            info = convert(source_file, destination, row.start, row.end, run=run)
        except MediaError as error:
            return Outcome(row, "failed", str(error))

        if _is_url(row.source) and not keep_downloads:
            source_file.unlink(missing_ok=True)
        with lock:
            if previous and previous.video != relative:
                (library / previous.video).unlink(missing_ok=True)
            catalog.upsert(_product(row, relative, fingerprint, info.duration))
            catalog_io.save(library, catalog)  # progress survives interruptions
        return Outcome(row, "updated" if previous else "added")

    good = [r for r in rows if r.ok]
    with ThreadPoolExecutor(max_workers=max(1, jobs)) as pool:
        futures = {pool.submit(process, row): row for row in good}
        for future in as_completed(futures):
            outcome = future.result()
            report.outcomes.append(outcome)
            symbol = {"added": "✓", "updated": "✓", "unchanged": "•", "failed": "✗"}[outcome.status]
            detail = f" — {outcome.message}" if outcome.message else ""
            log(f"{symbol} {outcome.row.name} [{outcome.status}]{detail}")

    catalog_io.save(library, catalog)

    referenced = {(library / p.video).resolve() for p in catalog.products}
    for video in sorted(videos.glob("*.mp4")):
        if video.resolve() not in referenced and not video.name.endswith(".part.mp4"):
            report.orphans.append(video)
    if prune:
        for orphan in report.orphans:
            orphan.unlink()
            report.pruned.append(orphan)
    if cache.exists() and not keep_downloads and not any(cache.iterdir()):
        shutil.rmtree(cache, ignore_errors=True)
    return report


def _product(row: ProductRow, video: str, fingerprint: str, duration: float | None) -> Product:
    return Product(
        codes=row.all_codes,
        name=row.name,
        video=video,
        brand=row.brand,
        category=row.category,
        shots=row.shots,
        price=row.price,
        description=row.description,
        effects=row.effects,
        source=row.source,
        duration=duration,
        fingerprint=fingerprint,
    )
