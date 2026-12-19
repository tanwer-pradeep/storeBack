import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Response

from .. import config, schemas, services
from ..catalog import catalog
from ..db import get_db

router = APIRouter(prefix="/cart", tags=["cart"])


@router.get("", response_model=schemas.CartOut)
def get_cart(cid: str = Depends(services.client_id), db: sqlite3.Connection = Depends(get_db)):
    return services.build_cart(db, cid)


@router.post("/items", response_model=schemas.CartOut, status_code=201)
def add_item(
    body: schemas.CartItemIn,
    cid: str = Depends(services.client_id),
    db: sqlite3.Connection = Depends(get_db),
):
    """Adds a line, or increases quantity if the same product+size+color is already in the bag."""
    product = catalog.get(body.product_id)
    if not product:
        raise HTTPException(404, "Product not found")
    size, color = services.validate_variant(product, body.size, body.color)
    row = db.execute(
        "SELECT id, quantity FROM cart_items WHERE client_id=? AND product_id=? AND size=? AND color=?",
        (cid, product["id"], size, color),
    ).fetchone()
    if row:
        qty = min(row["quantity"] + body.quantity, config.MAX_QTY_PER_LINE)
        db.execute("UPDATE cart_items SET quantity=? WHERE id=?", (qty, row["id"]))
    else:
        db.execute(
            "INSERT INTO cart_items (client_id, product_id, size, color, quantity) VALUES (?,?,?,?,?)",
            (cid, product["id"], size, color, body.quantity),
        )
    return services.build_cart(db, cid)


@router.patch("/items/{line_id}", response_model=schemas.CartOut)
def set_quantity(
    line_id: int,
    body: schemas.CartQtyIn,
    cid: str = Depends(services.client_id),
    db: sqlite3.Connection = Depends(get_db),
):
    """Sets the absolute quantity; 0 removes the line."""
    owned = db.execute(
        "SELECT id FROM cart_items WHERE id=? AND client_id=?", (line_id, cid)
    ).fetchone()
    if not owned:
        raise HTTPException(404, "Cart line not found")
    if body.quantity == 0:
        db.execute("DELETE FROM cart_items WHERE id=?", (line_id,))
    else:
        db.execute("UPDATE cart_items SET quantity=? WHERE id=?", (body.quantity, line_id))
    return services.build_cart(db, cid)


@router.delete("/items/{line_id}", response_model=schemas.CartOut)
def remove_item(
    line_id: int,
    cid: str = Depends(services.client_id),
    db: sqlite3.Connection = Depends(get_db),
):
    db.execute("DELETE FROM cart_items WHERE id=? AND client_id=?", (line_id, cid))
    return services.build_cart(db, cid)


@router.delete("", response_model=schemas.CartOut)
def clear_cart(cid: str = Depends(services.client_id), db: sqlite3.Connection = Depends(get_db)):
    db.execute("DELETE FROM cart_items WHERE client_id=?", (cid,))
    db.execute("DELETE FROM cart_meta WHERE client_id=?", (cid,))
    return services.build_cart(db, cid)


@router.put("/promo", response_model=schemas.CartOut)
def apply_promo(
    body: schemas.PromoIn,
    cid: str = Depends(services.client_id),
    db: sqlite3.Connection = Depends(get_db),
):
    code = services.normalize_code(body.code)
    if code not in config.PROMOS:
        raise HTTPException(
            422, "Invalid code. Try {}".format(" or ".join(config.PROMOS.keys()))
        )
    db.execute(
        "INSERT INTO cart_meta (client_id, promo_code) VALUES (?, ?) "
        "ON CONFLICT(client_id) DO UPDATE SET promo_code=excluded.promo_code",
        (cid, code),
    )
    return services.build_cart(db, cid)


@router.delete("/promo", response_model=schemas.CartOut)
def remove_promo(cid: str = Depends(services.client_id), db: sqlite3.Connection = Depends(get_db)):
    db.execute("DELETE FROM cart_meta WHERE client_id=?", (cid,))
    return services.build_cart(db, cid)
