import time
from datetime import datetime, timezone
from typing import Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query

from .. import config, schemas
from ..catalog import catalog

router = APIRouter(tags=["catalog"])


def _filter(
    category: str,
    vibe: Optional[str],
    q: Optional[str],
    max_price: Optional[int],
    plus_size: bool,
    sort: str,
) -> list:
    items = catalog.all()
    cat = category.strip().upper()
    if cat == "NEW IN":
        items = [p for p in items if p["is_new"]]
    elif cat == "SALE":
        items = [p for p in items if p["on_sale"]]
    elif cat != "ALL":
        items = [p for p in items if p["category"] == cat]
    if vibe:
        items = [p for p in items if (p["vibe"] or "").lower() == vibe.lower()]
    if max_price is not None:
        items = [p for p in items if p["price"] <= max_price]
    if plus_size:
        items = [p for p in items if p["plus_size"]]
    if q and q.strip():
        needle = q.strip().lower()
        items = [
            p
            for p in items
            if any(
                needle in (p[f] or "").lower()
                for f in ("title", "category", "vibe", "fabric", "description")
            )
        ]
    if sort == "price-asc":
        items = sorted(items, key=lambda p: p["price"])
    elif sort == "price-desc":
        items = sorted(items, key=lambda p: p["price"], reverse=True)
    elif sort == "newest":
        items = sorted(items, key=lambda p: not p["is_new"])
    return items


@router.get("/products", response_model=schemas.ProductList)
def list_products(
    category: str = Query("ALL", description="ALL, NEW IN, SALE or a category such as DRESSES"),
    vibe: Optional[str] = None,
    q: Optional[str] = Query(None, description="Search title/category/vibe/fabric"),
    max_price: Optional[int] = Query(None, alias="maxPrice", ge=0),
    plus_size: bool = Query(False, alias="plusSize"),
    sort: str = Query("featured", pattern="^(featured|price-asc|price-desc|newest)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, alias="pageSize", ge=1, le=100),
):
    items = _filter(category, vibe, q, max_price, plus_size, sort)
    start = (page - 1) * page_size
    return {
        "items": items[start : start + page_size],
        "total": len(items),
        "page": page,
        "page_size": page_size,
    }


@router.get("/products/suggestions", response_model=List[str])
def suggestions(q: str = Query("", max_length=60), limit: int = Query(6, ge=1, le=20)):
    needle = q.strip().lower()
    titles = [p["title"] for p in catalog.all()]
    if needle:
        titles = [t for t in titles if needle in t.lower()]
    return titles[:limit]


@router.get("/products/{product_id}", response_model=schemas.Product)
def get_product(product_id: str):
    product = catalog.get(product_id)
    if not product:
        raise HTTPException(404, "Product not found")
    return product


@router.get("/categories", response_model=List[schemas.CategoryOut])
def categories():
    """Navigation list: ALL, NEW IN, real categories, SALE."""
    products = catalog.all()
    counts: Dict[str, int] = {}
    cover: Dict[str, Optional[str]] = {}
    for p in products:
        counts[p["category"]] = counts.get(p["category"], 0) + 1
        cover.setdefault(p["category"], p["images"][0] if p["images"] else None)
    out = [
        {"name": "ALL", "count": len(products), "image": None},
        {"name": "NEW IN", "count": sum(p["is_new"] for p in products), "image": None},
    ]
    out += [{"name": c, "count": n, "image": cover[c]} for c, n in counts.items()]
    out.append({"name": "SALE", "count": sum(p["on_sale"] for p in products), "image": None})
    return out


@router.get("/vibes", response_model=List[str])
def vibes():
    return sorted({p["vibe"] for p in catalog.all() if p["vibe"]})


@router.get("/size-chart", response_model=List[schemas.SizeChartRow])
def size_chart():
    return config.SIZE_CHART


@router.get("/flash-sale", response_model=schemas.FlashSale)
def flash_sale():
    """Server-driven countdown: repeating windows so every visitor sees the same clock."""
    now = int(time.time())
    window = config.FLASH_SALE_WINDOW_SECONDS
    end = (now // window + 1) * window
    return {
        "ends_at": datetime.fromtimestamp(end, tz=timezone.utc).isoformat(),
        "seconds_left": end - now,
        "products": [p for p in catalog.all() if p["flash_deal"]],
    }


@router.get("/config", response_model=schemas.StoreConfig)
def store_config():
    return {
        "currency": config.CURRENCY,
        "free_shipping_threshold": config.FREE_SHIPPING_THRESHOLD,
        "shipping_fee": config.SHIPPING_FEE,
        "max_qty_per_line": config.MAX_QTY_PER_LINE,
        "sizes": config.ALL_SIZES,
        "promo_messages": config.PROMO_MESSAGES,
    }
