"""Central configuration. Everything can be overridden with environment variables."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

# Folder that holds one sub-folder per product (photos + size chart image).
PRODUCT_DIR = Path(
    os.getenv("PRODUCT_DIR", str(DATA_DIR / "productList"))
).resolve()

# Editable catalog metadata (titles, prices, sizes ...). Auto-created on first run.
PRODUCTS_META = Path(os.getenv("PRODUCTS_META", str(DATA_DIR / "products.json")))
DB_PATH = Path(os.getenv("DB_PATH", str(DATA_DIR / "store.db")))

CORS_ORIGINS = [
    o.strip()
    for o in os.getenv(
        "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",")
    if o.strip()
]

CURRENCY = "INR"
FREE_SHIPPING_THRESHOLD = 990
SHIPPING_FEE = 79
MAX_QTY_PER_LINE = 10

ALL_SIZES = ["XS", "S", "M", "L", "XL", "2XL", "3XL", "4XL", "5XL"]
PLUS_SIZES = {"2XL", "3XL", "4XL", "5XL"}

# Placeholder price used until real prices are entered in products.json
DEFAULT_PRICE = 1499

PROMOS = {
    "ELVORA20": {"type": "percent", "value": 20, "label": "20% off your first order"},
    "FIRST100": {"type": "flat", "value": 100, "label": "Flat ₹100 off"},
}

PROMO_MESSAGES = [
    "FREE SHIPPING ON ORDERS OVER ₹990 | USE CODE: ELVORA20 FOR 20% OFF FIRST ORDER",
    "STUDENT & GEN-Z CLUB: EXTRA ₹100 OFF WITH CODE FIRST100",
]

FLASH_SALE_WINDOW_SECONDS = 3 * 3600

# Body measurements in inches (transcribed from the Elvora Luxe size chart image)
SIZE_CHART = [
    {"size": "XS", "shoulder": "13.5", "bust": "30-31", "waist": "26-27", "hip": "32-33"},
    {"size": "S", "shoulder": "14", "bust": "32-33", "waist": "28-29", "hip": "34-35"},
    {"size": "M", "shoulder": "14.5", "bust": "34-35", "waist": "30-31", "hip": "36-37"},
    {"size": "L", "shoulder": "15", "bust": "36-37", "waist": "32-33", "hip": "38-39"},
    {"size": "XL", "shoulder": "15.5", "bust": "38-39", "waist": "34-35", "hip": "40-41"},
    {"size": "2XL", "shoulder": "16", "bust": "40-41", "waist": "36-37", "hip": "42-43"},
    {"size": "3XL", "shoulder": "16.5", "bust": "42-43", "waist": "38-39", "hip": "44-45"},
    {"size": "4XL", "shoulder": "17", "bust": "44-45", "waist": "40-41", "hip": "46-47"},
    {"size": "5XL", "shoulder": "17.5", "bust": "46-47", "waist": "42-43", "hip": "48-49"},
]
