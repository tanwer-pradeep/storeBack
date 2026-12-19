"""Scan the photo folders and add/refresh entries in data/products.json.

    python -m scripts.sync_catalog

* Each sub-folder of data/productList is one product ("Dress (14)" -> id dress-014).
* Images whose name contains "size chart" become the size chart; the rest are photos.
* New products get placeholder title/price. Existing entries are never overwritten;
  only keys that are missing (e.g. images on an older file) are filled in.
* URLs written here are local (/media/...). Run scripts/upload_images.mjs afterwards to
  upload them to Vercel Blob and swap in the public URLs.
"""
import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import config  # noqa: E402
from app.catalog import EDITABLE_DEFAULTS  # noqa: E402

IMG_EXT = {".jpg", ".jpeg", ".png", ".webp"}
_FOLDER_RE = re.compile(r"^(?P<name>.+?)(?:\s*\((?P<n>\d+)\))?$")
CATEGORY_MAP = {
    "dress": "DRESSES",
    "dresses": "DRESSES",
    "top": "TOPS",
    "tops": "TOPS",
    "denim": "DENIM",
    "co-ord": "CO-ORDS",
    "co-ords": "CO-ORDS",
    "coord": "CO-ORDS",
    "winter": "WINTER EDIT",
    "accessories": "ACCESSORIES",
}


def _nat(s: str) -> list:
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", s)]


def _media_url(folder: str, filename: str) -> str:
    return "/media/{}/{}".format(quote(folder), quote(filename))


def scan(root: Path) -> List[Dict[str, Any]]:
    if not root.is_dir():
        return []
    found = []
    folders = sorted(
        (p for p in root.iterdir() if p.is_dir() and not p.name.startswith(".")),
        key=lambda p: _nat(p.name),
    )
    for d in folders:
        m = _FOLDER_RE.match(d.name.strip())
        base, n = m.group("name").strip(), int(m.group("n") or 1)
        files = sorted(
            (f for f in d.iterdir() if f.is_file() and f.suffix.lower() in IMG_EXT),
            key=lambda f: _nat(f.name),
        )
        photos = [f for f in files if "size chart" not in f.name.lower()]
        charts = [f for f in files if "size chart" in f.name.lower()]
        if not photos:
            continue
        slug = re.sub(r"[^a-z0-9]+", "-", base.lower()).strip("-")
        found.append(
            {
                "id": "{}-{:03d}".format(slug, n),
                "folder": d.name,
                "title": "Elvora Lux {} {}".format(base, n),
                "category": CATEGORY_MAP.get(slug, base.upper()),
                "images": [_media_url(d.name, f.name) for f in photos],
                "size_chart_url": _media_url(d.name, charts[0].name) if charts else None,
            }
        )
    return found


def sync(product_dir: Path, meta_path: Path) -> Dict[str, int]:
    meta: Dict[str, Dict[str, Any]] = {}
    if meta_path.exists():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    added = filled = 0
    for s in scan(product_dir):
        pid = s.pop("id")
        entry = meta.get(pid)
        if entry is None:
            entry = {}
            meta[pid] = entry
            added += 1
            defaults = json.loads(json.dumps(EDITABLE_DEFAULTS))
        else:
            defaults = {}
        before = len(entry)
        for key, value in {**defaults, **s}.items():
            entry.setdefault(key, value)
        if before and len(entry) > before:
            filled += 1
    meta_path.parent.mkdir(parents=True, exist_ok=True)
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"added": added, "filled": filled, "total": len(meta)}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--product-dir", type=Path, default=config.PRODUCT_DIR)
    ap.add_argument("--meta", type=Path, default=config.PRODUCTS_META)
    args = ap.parse_args()
    result = sync(args.product_dir, args.meta)
    print("products.json updated: {added} added, {filled} back-filled, {total} total".format(**result))


if __name__ == "__main__":
    main()
