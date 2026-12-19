import sqlite3

from fastapi import APIRouter, Depends, HTTPException

from .. import schemas, services
from ..catalog import catalog
from ..db import get_db

router = APIRouter(prefix="/wishlist", tags=["wishlist"])


def _out(db: sqlite3.Connection, cid: str) -> dict:
    rows = db.execute(
        "SELECT product_id FROM wishlist WHERE client_id=? ORDER BY created_at, rowid", (cid,)
    ).fetchall()
    ids = [r["product_id"] for r in rows if catalog.get(r["product_id"])]
    return {"product_ids": ids, "items": [catalog.get(i) for i in ids]}


@router.get("", response_model=schemas.WishlistOut)
def get_wishlist(cid: str = Depends(services.client_id), db: sqlite3.Connection = Depends(get_db)):
    return _out(db, cid)


@router.put("/{product_id}", response_model=schemas.WishlistOut)
def add(product_id: str, cid: str = Depends(services.client_id), db: sqlite3.Connection = Depends(get_db)):
    if not catalog.get(product_id):
        raise HTTPException(404, "Product not found")
    db.execute("INSERT OR IGNORE INTO wishlist (client_id, product_id) VALUES (?,?)", (cid, product_id))
    return _out(db, cid)


@router.delete("/{product_id}", response_model=schemas.WishlistOut)
def remove(product_id: str, cid: str = Depends(services.client_id), db: sqlite3.Connection = Depends(get_db)):
    db.execute("DELETE FROM wishlist WHERE client_id=? AND product_id=?", (cid, product_id))
    return _out(db, cid)


@router.post("/{product_id}/toggle", response_model=schemas.WishlistToggleOut)
def toggle(product_id: str, cid: str = Depends(services.client_id), db: sqlite3.Connection = Depends(get_db)):
    """Heart button: save if absent, remove if present."""
    if not catalog.get(product_id):
        raise HTTPException(404, "Product not found")
    exists = db.execute(
        "SELECT 1 FROM wishlist WHERE client_id=? AND product_id=?", (cid, product_id)
    ).fetchone()
    if exists:
        db.execute("DELETE FROM wishlist WHERE client_id=? AND product_id=?", (cid, product_id))
    else:
        db.execute("INSERT INTO wishlist (client_id, product_id) VALUES (?,?)", (cid, product_id))
    return {"product_id": product_id, "saved": not exists}
