"""Reading and writing the drive catalog (``PFFireworks/catalog.json``).

``catalog.json`` is what the TV app reads. ``catalog.csv`` is written next to it
as a human-friendly copy merchants can open in Excel; the app reads the CSV only
when the JSON is missing.
"""

from __future__ import annotations

import csv
import json
import os
import tempfile
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from . import CATALOG_CSV, CATALOG_JSON, CATALOG_VERSION, VIDEOS_DIR
from .barcode import match_key

CSV_COLUMNS = ["codes", "name", "video", "brand", "category", "shots", "price", "description", "effects", "source"]


@dataclass
class Product:
    codes: list[str]
    name: str
    video: str  # path relative to the PFFireworks folder, always with "/"
    brand: str = ""
    category: str = ""
    shots: int | None = None
    price: str = ""
    description: str = ""
    effects: list[str] = field(default_factory=list)
    source: str = ""
    duration: float | None = None
    fingerprint: str = ""

    @property
    def keys(self) -> list[str]:
        return [k for k in (match_key(c) for c in self.codes) if k]


@dataclass
class Store:
    name: str = "PF Fireworks"
    tagline: str = "Scan any firework to watch it light up the sky"


@dataclass
class Settings:
    muted: bool = False
    show_price: bool = True
    # Seconds of no scans before the TV starts playing random demos on mute (0 = never).
    showcase_after_seconds: int = 90


@dataclass
class Catalog:
    store: Store = field(default_factory=Store)
    settings: Settings = field(default_factory=Settings)
    products: list[Product] = field(default_factory=list)

    def find(self, code: str) -> Product | None:
        key = match_key(code)
        if not key:
            return None
        return next((p for p in self.products if key in p.keys), None)

    def upsert(self, product: Product) -> None:
        """Insert a product, replacing any product that shares one of its codes."""
        new_keys = set(product.keys)
        self.products = [p for p in self.products if not new_keys.intersection(p.keys)]
        self.products.append(product)

    def to_json(self) -> dict:
        return {
            "version": CATALOG_VERSION,
            "generatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "generator": "pf-fireworks-builder",
            "store": asdict(self.store),
            "settings": {
                "muted": self.settings.muted,
                "showPrice": self.settings.show_price,
                "showcaseAfterSeconds": self.settings.showcase_after_seconds,
            },
            "products": [
                {k: v for k, v in {
                    "codes": p.codes,
                    "name": p.name,
                    "video": p.video,
                    "brand": p.brand,
                    "category": p.category,
                    "shots": p.shots,
                    "price": p.price,
                    "description": p.description,
                    "effects": p.effects,
                    "source": p.source,
                    "duration": round(p.duration, 2) if p.duration else None,
                    "fingerprint": p.fingerprint,
                }.items() if v not in (None, "", [])}
                for p in sorted(self.products, key=lambda p: p.name.lower())
            ],
        }


def load(library: Path) -> Catalog:
    """Load an existing catalog, or return an empty one if there isn't one yet."""
    path = library / CATALOG_JSON
    if not path.exists():
        return Catalog()
    data = json.loads(path.read_text(encoding="utf-8"))
    store = data.get("store", {})
    settings = data.get("settings", {})
    catalog = Catalog(
        store=Store(name=store.get("name", Store.name), tagline=store.get("tagline", Store.tagline)),
        settings=Settings(
            muted=bool(settings.get("muted", False)),
            show_price=bool(settings.get("showPrice", True)),
            showcase_after_seconds=int(settings.get("showcaseAfterSeconds", 90)),
        ),
    )
    for item in data.get("products", []):
        catalog.products.append(Product(
            codes=[str(c) for c in item.get("codes", [])],
            name=item.get("name", ""),
            video=item.get("video", ""),
            brand=item.get("brand", ""),
            category=item.get("category", ""),
            shots=item.get("shots"),
            price=item.get("price", ""),
            description=item.get("description", ""),
            effects=list(item.get("effects", [])),
            source=item.get("source", ""),
            duration=item.get("duration"),
            fingerprint=item.get("fingerprint", ""),
        ))
    return catalog


def _atomic_write(path: Path, text: str) -> None:
    """Write via a temp file so pulling the drive mid-write never leaves half a catalog."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=path.parent, prefix=".tmp-", suffix=path.suffix)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, path)
    except BaseException:
        Path(temp).unlink(missing_ok=True)
        raise


def save(library: Path, catalog: Catalog) -> None:
    _atomic_write(library / CATALOG_JSON, json.dumps(catalog.to_json(), indent=2, ensure_ascii=False) + "\n")

    import io
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(CSV_COLUMNS)
    for p in sorted(catalog.products, key=lambda p: p.name.lower()):
        writer.writerow([
            " | ".join(p.codes), p.name, p.video, p.brand, p.category,
            p.shots if p.shots is not None else "", p.price, p.description,
            ", ".join(p.effects), p.source,
        ])
    _atomic_write(library / CATALOG_CSV, buffer.getvalue())


def video_path(stem: str) -> str:
    return f"{VIDEOS_DIR}/{stem}.mp4"
