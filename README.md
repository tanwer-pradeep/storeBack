# Elvora Lux API

FastAPI backend for the storefront. Products come from `data/productList`, everything else is stored in SQLite (`data/store.db`).

## Run locally

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000   # docs at http://localhost:8000/docs
pytest
```

With no `DATABASE_URL` the API uses a local SQLite file (`data/store.db`); with `DATABASE_URL`
set it uses Postgres. Env vars are listed in `.env.example`.

## Catalog data

`data/products.json` is the single source of truth (committed, read-only at runtime). Each entry
has the image URLs plus hand-editable fields: title, price, originalPrice, sizes, colors, badge, fabric ...

```bash
python -m scripts.sync_catalog      # add new folders from data/productList (never overwrites your edits)
```

To move photos to Vercel Blob (one-off, and again whenever you add photos):

```bash
cd scripts && npm install
BLOB_READ_WRITE_TOKEN=... node upload_images.mjs --dry-run   # preview
BLOB_READ_WRITE_TOKEN=... node upload_images.mjs             # upload + rewrite URLs in products.json
```

Commit the updated `products.json`, then push to redeploy.

## Deploy to Vercel

1. Vercel dashboard: **Add New -> Project**, import this repo (leave the Root Directory as is).
2. **Storage tab -> Create -> Neon (Postgres)**, connect it to the project. This adds `DATABASE_URL`.
3. **Storage tab -> Create -> Blob**, connect it. This adds `BLOB_READ_WRITE_TOKEN`
   (also run `vercel env pull` or copy it for the upload script above).
4. Settings -> Environment Variables: set `CORS_ORIGINS` to your frontend URL(s).
5. Run the upload script, commit `data/products.json`, push. Vercel redeploys.
6. Check `https://<project>.vercel.app/api/health` and `/docs`.

Tables are created automatically on the first request. `index.py` is the Vercel entrypoint.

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

Image URLs are inside each product (Vercel Blob in production; `/media/...` locally).

## Not built yet

Real auth/accounts, online payments, inventory counts per size, an admin UI/auth
(`/admin/reload-catalog` is unauthenticated: dev only), order emails.
