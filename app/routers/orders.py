import json
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, Depends, HTTPException

from .. import config, schemas, services
from ..db import get_db

router = APIRouter(tags=["orders"])


def _row_to_order(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "status": row["status"],
        "items": json.loads(row["items"]),
        "subtotal": row["subtotal"],
        "discount": row["discount"],
        "shipping": row["shipping"],
        "total": row["total"],
        "promo_code": row["promo_code"],
        "payment_method": row["payment_method"],
        "customer": json.loads(row["customer"]),
        "created_at": row["created_at"],
    }


@router.post("/promos/validate", response_model=schemas.PromoOut)
def validate_promo(body: schemas.PromoCheckIn):
    """Stateless check, e.g. to preview a discount before applying it to the cart."""
    code = services.normalize_code(body.code)
    promo = config.PROMOS.get(code)
    if not promo:
        return {
            "code": code,
            "valid": False,
            "message": "Invalid code. Try {}".format(" or ".join(config.PROMOS.keys())),
        }
    discount = services.promo_discount(code, body.subtotal)
    return {
        "code": code,
        "valid": True,
        "label": promo["label"],
        "discount": discount,
        "message": "Code {} applied!".format(code),
    }


@router.post("/orders/checkout", response_model=schemas.OrderOut, status_code=201)
def checkout(
    body: schemas.CheckoutIn,
    cid: str = Depends(services.client_id),
    db: sqlite3.Connection = Depends(get_db),
):
    """Turns the visitor's cart into an order (prices re-computed server side),
    then empties the cart and clears the promo."""
    lines = services.cart_lines(db, cid)
    if not lines:
        raise HTTPException(409, "Your bag is empty.")
    promo_row = db.execute("SELECT promo_code FROM cart_meta WHERE client_id=?", (cid,)).fetchone()
    promo = promo_row["promo_code"] if promo_row else None
    t = services.totals(lines, promo)

    items = [
        {
            "product_id": l["product"]["id"],
            "title": l["product"]["title"],
            "image": l["product"]["images"][0] if l["product"]["images"] else None,
            "size": l["size"],
            "color": l["color"],
            "quantity": l["quantity"],
            "unit_price": l["product"]["price"],
            "line_total": l["line_total"],
        }
        for l in lines
    ]
    order_id = "ELV-" + uuid.uuid4().hex[:8].upper()
    created = datetime.now(timezone.utc).isoformat()
    customer = body.customer.model_dump()
    db.execute(
        "INSERT INTO orders (id, client_id, status, subtotal, discount, shipping, total, promo_code,"
        " payment_method, customer, items, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        (
            order_id, cid, "CONFIRMED", t["subtotal"], t["discount"], t["shipping"], t["total"],
            promo, body.payment_method, json.dumps(customer), json.dumps(items), created,
        ),
    )
    db.execute("DELETE FROM cart_items WHERE client_id=?", (cid,))
    db.execute("DELETE FROM cart_meta WHERE client_id=?", (cid,))
    row = db.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
    return _row_to_order(row)


@router.get("/orders", response_model=List[schemas.OrderOut])
def my_orders(cid: str = Depends(services.client_id), db: sqlite3.Connection = Depends(get_db)):
    rows = db.execute(
        "SELECT * FROM orders WHERE client_id=? ORDER BY created_at DESC", (cid,)
    ).fetchall()
    return [_row_to_order(r) for r in rows]


@router.get("/orders/{order_id}", response_model=schemas.OrderOut)
def get_order(
    order_id: str,
    cid: str = Depends(services.client_id),
    db: sqlite3.Connection = Depends(get_db),
):
    row = db.execute(
        "SELECT * FROM orders WHERE id=? AND client_id=?", (order_id.upper(), cid)
    ).fetchone()
    if not row:
        raise HTTPException(404, "Order not found")
    return _row_to_order(row)


@router.post("/newsletter", response_model=schemas.NewsletterOut)
def subscribe(body: schemas.NewsletterIn, db: sqlite3.Connection = Depends(get_db)):
    db.execute("INSERT OR IGNORE INTO newsletter (email) VALUES (?)", (body.email.lower(),))
    return {
        "message": "Welcome to Elvora Lux Club!",
        "promo_code": "ELVORA20",
    }
