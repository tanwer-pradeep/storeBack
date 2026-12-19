"""Shared business logic: client identity, promo rules and cart pricing."""
import re
import sqlite3
from typing import Any, Dict, List, Optional, Tuple

from fastapi import Header, HTTPException

from . import config
from .catalog import catalog

_CLIENT_RE = re.compile(r"^[A-Za-z0-9_-]{8,64}$")


def client_id(x_client_id: Optional[str] = Header(None)) -> str:
    """Anonymous visitor id. The frontend generates a UUID once, keeps it in
    localStorage and sends it as the X-Client-Id header on every request."""
    if not x_client_id or not _CLIENT_RE.match(x_client_id):
        raise HTTPException(
            status_code=400,
            detail="Missing or invalid X-Client-Id header (8-64 chars: letters, digits, - _).",
        )
    return x_client_id


# ---------- promos ----------
def normalize_code(code: str) -> str:
    return code.strip().upper()


def promo_discount(code: Optional[str], subtotal: int) -> int:
    promo = config.PROMOS.get(code or "")
    if not promo or subtotal <= 0:
        return 0
    if promo["type"] == "percent":
        return round(subtotal * promo["value"] / 100)
    return min(int(promo["value"]), subtotal)


def shipping_for(subtotal: int) -> int:
    if subtotal == 0 or subtotal >= config.FREE_SHIPPING_THRESHOLD:
        return 0
    return config.SHIPPING_FEE


# ---------- cart ----------
def _get_promo(db: sqlite3.Connection, cid: str) -> Optional[str]:
    row = db.execute("SELECT promo_code FROM cart_meta WHERE client_id=?", (cid,)).fetchone()
    return row["promo_code"] if row else None


def cart_lines(db: sqlite3.Connection, cid: str) -> List[Dict[str, Any]]:
    """Cart rows joined with live catalog data. Lines whose product no longer
    exists or is out of stock are dropped from the result."""
    rows = db.execute(
        "SELECT id, product_id, size, color, quantity FROM cart_items WHERE client_id=? ORDER BY id",
        (cid,),
    ).fetchall()
    lines = []
    for r in rows:
        p = catalog.get(r["product_id"])
        if not p or not p["in_stock"]:
            continue
        lines.append(
            {
                "id": r["id"],
                "product": p,
                "size": r["size"],
                "color": r["color"],
                "quantity": r["quantity"],
                "line_total": p["price"] * r["quantity"],
            }
        )
    return lines


def totals(lines: List[Dict[str, Any]], promo_code: Optional[str]) -> Dict[str, Any]:
    subtotal = sum(l["line_total"] for l in lines)
    discount = promo_discount(promo_code, subtotal)
    shipping = shipping_for(subtotal)
    return {
        "subtotal": subtotal,
        "discount": discount,
        "shipping": shipping,
        "total": max(0, subtotal - discount + shipping),
    }


def build_cart(db: sqlite3.Connection, cid: str) -> Dict[str, Any]:
    lines = cart_lines(db, cid)
    promo = _get_promo(db, cid)
    t = totals(lines, promo)
    return {
        "items": [
            {
                "id": l["id"],
                "product": {
                    "id": l["product"]["id"],
                    "title": l["product"]["title"],
                    "category": l["product"]["category"],
                    "price": l["product"]["price"],
                    "original_price": l["product"]["original_price"],
                    "image": l["product"]["images"][0] if l["product"]["images"] else None,
                    "size_chart_url": l["product"]["size_chart_url"],
                },
                "size": l["size"],
                "color": l["color"],
                "quantity": l["quantity"],
                "line_total": l["line_total"],
            }
            for l in lines
        ],
        "item_count": sum(l["quantity"] for l in lines),
        "promo_code": promo,
        "free_shipping_threshold": config.FREE_SHIPPING_THRESHOLD,
        "amount_for_free_shipping": max(0, config.FREE_SHIPPING_THRESHOLD - t["subtotal"]),
        **t,
    }


def validate_variant(product: Dict[str, Any], size: str, color: Optional[str]) -> Tuple[str, str]:
    if not product["in_stock"]:
        raise HTTPException(409, "This product is out of stock.")
    if size not in product["sizes"]:
        raise HTTPException(422, "Size {} is not available. Choose one of: {}".format(size, ", ".join(product["sizes"])))
    names = [c["name"] for c in product["colors"]]
    if names:
        chosen = color or names[0]
        if chosen not in names:
            raise HTTPException(422, "Color {} is not available. Choose one of: {}".format(chosen, ", ".join(names)))
    else:
        chosen = color or "Default"
    return size, chosen
