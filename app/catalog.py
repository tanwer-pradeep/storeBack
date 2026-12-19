"""Builds the product catalog from the productList folder.

Each sub-folder (e.g. "Dress (14)") is one product:
  * every image whose name does not contain "size chart" is a product photo
  * an image whose name contains "size chart" is that product's size chart

Names, prices, sizes, colors ... are not in the folder, so they live in
data/products.json (auto-created with placeholders, edit it freely). New
folders are appended to that file on the next startup; existing edits are kept.
"""
import json
import re
from typing import Any, Dict, List, Optional
from urllib.parse import quote

from . import config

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

# Fields a human edits in products.json
EDITABLE_DEFAULTS: Dict[str, Any] = {
    "title": None,
    "price": config.DEFAULT_PRICE,
    "original_price": None,
    "vibe": None,
    "badge": None,
    "badge_type": None,
    "is_new": False,
    "flash_deal": False,
    "in_stock": True,
    "colors": [],  # [{"name": "Ivory", "hex": "#FAF5FF"}]
    "sizes": list(config.ALL_SIZES),
    "fabric": None,
    "fit_notes": None,
    "styling_tip": None,
    "description": None,
}


def _nat(s: str) -> list:
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", s)]


def _media_url(folder: str, filename: str) -> str:
    return "/media/{}/{}".format(quote(folder), quote(filename))


def _scan() -> List[Dict[str, Any]]:
    root = config.PRODUCT_DIR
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
                "base": base,
                "n": n,
                "category": CATEGORY_MAP.get(slug, base.upper()),
                "images": [_media_url(d.name, f.name) for f in photos],
                "size_chart_url": _media_url(d.name, charts[0].name) if charts else None,
            }
        )
    return found


def _sync_meta(scanned: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    path = config.PRODUCTS_META
    meta: Dict[str, Dict[str, Any]] = {}
    if path.exists():
        meta = json.loads(path.read_text(encoding="utf-8"))
    changed = False
    for s in scanned:
        if s["id"] not in meta:
            entry = {"folder": s["folder"]}
            entry.update(json.loads(json.dumps(EDITABLE_DEFAULTS)))
            entry["title"] = "Elvora Lux {} {}".format(s["base"], s["n"])
            meta[s["id"]] = entry
            changed = True
    if changed:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    return meta


def _build(scanned: Dict[str, Any], meta: Dict[str, Any]) -> Dict[str, Any]:
    m = dict(EDITABLE_DEFAULTS)
    m.update({k: v for k, v in meta.items() if k in EDITABLE_DEFAULTS})
    price = int(m["price"])
    original = m["original_price"]
    sizes = m["sizes"] or list(config.ALL_SIZES)
    return {
        "id": scanned["id"],
        "title": m["title"] or "Elvora Lux {} {}".format(scanned["base"], scanned["n"]),
        "category": scanned["category"],
        "vibe": m["vibe"],
        "price": price,
        "original_price": original,
        "discount_percent": (
            round((original - price) * 100 / original)
            if original and original > price
            else 0
        ),
        "badge": m["badge"],
        "badge_type": m["badge_type"],
        "is_new": bool(m["is_new"]),
        "on_sale": bool(original and original > price),
        "plus_size": any(s in config.PLUS_SIZES for s in sizes),
        "flash_deal": bool(m["flash_deal"]),
        "in_stock": bool(m["in_stock"]),
        "images": scanned["images"],
        "colors": m["colors"] or [],
        "sizes": sizes,
        "fabric": m["fabric"],
        "fit_notes": m["fit_notes"],
        "styling_tip": m["styling_tip"],
        "description": m["description"],
        "size_chart_url": scanned["size_chart_url"],
    }


class Catalog:
    def __init__(self) -> None:
        self.products: Dict[str, Dict[str, Any]] = {}

    def reload(self) -> None:
        scanned = _scan()
        meta = _sync_meta(scanned)
        self.products = {s["id"]: _build(s, meta.get(s["id"], {})) for s in scanned}

    def all(self) -> List[Dict[str, Any]]:
        return list(self.products.values())

    def get(self, product_id: str) -> Optional[Dict[str, Any]]:
        return self.products.get(product_id)


catalog = Catalog()
