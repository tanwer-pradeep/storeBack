from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from . import config
from .catalog import catalog
from .db import init_db
from .routers import cart, catalog as catalog_router, orders, wishlist


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    catalog.reload()
    yield


app = FastAPI(title="Elvora Lux API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Local dev only: serves photos from data/productList. In production the product image URLs
# point at Vercel Blob and this folder does not exist (mount is then a harmless 404).
app.mount("/media", StaticFiles(directory=str(config.PRODUCT_DIR), check_dir=False), name="media")

app.include_router(catalog_router.router, prefix="/api")
app.include_router(cart.router, prefix="/api")
app.include_router(wishlist.router, prefix="/api")
app.include_router(orders.router, prefix="/api")


@app.get("/api/health", tags=["meta"])
def health():
    return {"status": "ok", "products": len(catalog.all())}


@app.post("/api/admin/reload-catalog", tags=["meta"])
def reload_catalog():
    """Re-read products.json without restarting (dev convenience)."""
    catalog.reload()
    return {"products": len(catalog.all())}
