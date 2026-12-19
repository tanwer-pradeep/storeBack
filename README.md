# Elvora Lux API

FastAPI backend for the storefront. Products come from `data/productList`, everything else is stored in SQLite (`data/store.db`).

## Run

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000   # docs at http://localhost:8000/docs
pytest
```

Env vars: `PRODUCT_DIR`, `PRODUCTS_META`, `DB_PATH`, `CORS_ORIGINS` (see `app/config.py`).

## Catalog data

Each sub-folder of `productList` is one product (photos + the image named `size chart*`).
Names, prices, sizes, colors, badges ... go in `data/products.json` (auto-created with
placeholders, ids like `dress-001`). Edit it, then restart or `POST /api/admin/reload-catalog`.
New folders are appended automatically; your edits are never overwritten.

## Identity

No login yet. The frontend creates a UUID once, stores it in `localStorage` and sends it as the
`X-Client-Id` header on cart, wishlist and order calls. JSON is camelCase.

## Endpoints (all under `/api`)

| Method | Path | Purpose |
|---|---|---|
| GET | `/products` | List: `category`, `vibe`, `q`, `maxPrice`, `plusSize`, `sort`, `page`, `pageSize` |
| GET | `/products/{id}` | Product detail (PDP) |
| GET | `/products/suggestions?q=` | Search dropdown |
| GET | `/categories`, `/vibes` | Nav pills / filters |
| GET | `/size-chart` | Size table (XS-5XL) |
| GET | `/flash-sale` | Countdown end + flash products |
| GET | `/config` | Shipping threshold/fee, promo ticker, sizes |
| GET | `/cart` | Cart with totals |
| POST | `/cart/items` | Add `{productId,size,color?,quantity?}` (merges same variant) |
| PATCH / DELETE | `/cart/items/{lineId}` | Set quantity (0 removes) / remove |
| DELETE | `/cart` | Empty bag |
| PUT / DELETE | `/cart/promo` | Apply `{code}` / remove |
| POST | `/promos/validate` | Stateless code check |
| GET | `/wishlist` | Saved products |
| PUT / DELETE | `/wishlist/{id}` | Add / remove |
| POST | `/wishlist/{id}/toggle` | Heart button |
| POST | `/orders/checkout` | Create order from cart (customer details required, COD) |
| GET | `/orders`, `/orders/{id}` | Order history / confirmation |
| POST | `/newsletter` | Footer signup |
| GET | `/health` | Liveness |

Images are served at `/media/<folder>/<file>` (URLs are already in each product).

## Not built yet

Real auth/accounts, online payments, inventory counts per size, an admin UI/auth
(`/admin/reload-catalog` is unauthenticated: dev only), order emails.
