"""Product catalog, loaded from data/products.json.

products.json is the single source of truth and is READ-ONLY at runtime (Vercel's
filesystem is read-only). It is generated/extended by scripts/sync_catalog.py from the
photo folders, and photo URLs are switched to Vercel Blob by scripts/upload_images.mjs.

Entry shape (key = product id, e.g. "dress-001"):
  folder, category, images[], size_chart_url   <- set by the scripts
  title, price, original_price, vibe, badge, badge_type, is_new, flash_deal,
  in_stock, colors[{name,hex}], sizes[], fabric, fit_notes, styling_tip, description
                                               <- edit by hand
"""
import json
from typing import Any, Dict, List, Optional

from . import config

# Hand-editable fields and their defaults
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


def _build(product_id: str, entry: Dict[str, Any]) -> Dict[str, Any]:
    m = dict(EDITABLE_DEFAULTS)
    m.update({k: v for k, v in entry.items() if k in EDITABLE_DEFAULTS})
    price = int(m["price"])
    original = m["original_price"]
    sizes = m["sizes"] or list(config.ALL_SIZES)
    return {
        "id": product_id,
        "title": m["title"] or product_id,
        "category": entry.get("category") or "OTHER",
        "vibe": m["vibe"],
        "price": price,
        "original_price": original,
        "discount_percent": (
            round((original - price) * 100 / original) if original and original > price else 0
        ),
        "badge": m["badge"],
        "badge_type": m["badge_type"],
        "is_new": bool(m["is_new"]),
        "on_sale": bool(original and original > price),
        "plus_size": any(s in config.PLUS_SIZES for s in sizes),
        "flash_deal": bool(m["flash_deal"]),
        "in_stock": bool(m["in_stock"]),
        "images": entry.get("images") or [],
        "colors": m["colors"] or [],
        "sizes": sizes,
        "fabric": m["fabric"],
        "fit_notes": m["fit_notes"],
        "styling_tip": m["styling_tip"],
        "description": m["description"],
        "size_chart_url": entry.get("size_chart_url"),
    }


class Catalog:
    def __init__(self) -> None:
        self._products: Dict[str, Dict[str, Any]] = {}
        self._loaded = False

    def reload(self) -> None:
        path = config.PRODUCTS_META
        raw = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        self._products = {pid: _build(pid, entry) for pid, entry in raw.items()}
        self._loaded = True

    def _ensure(self) -> None:
        # Lazy: serverless platforms don't guarantee startup hooks run.
        if not self._loaded:
            self.reload()

    @property
    def products(self) -> Dict[str, Dict[str, Any]]:
        self._ensure()
        return self._products

    def all(self) -> List[Dict[str, Any]]:
        return list(self.products.values())

    def get(self, product_id: str) -> Optional[Dict[str, Any]]:
        return self.products.get(product_id)


catalog = Catalog()
