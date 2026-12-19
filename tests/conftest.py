import os
import sys
import tempfile
from pathlib import Path

import pytest

# Isolated catalog + DB, configured BEFORE the app is imported.
_tmp = Path(tempfile.mkdtemp())
_products = _tmp / "productList"
for name, photos in {"Dress": 2, "Dress (2)": 1, "Dress (10)": 3}.items():
    d = _products / name
    d.mkdir(parents=True)
    for i in range(photos):
        (d / "item ({}).jpeg".format(i + 1)).write_bytes(b"x")
    (d / "size chart.jpeg").write_bytes(b"x")

os.environ["PRODUCT_DIR"] = str(_products)
os.environ["PRODUCTS_META"] = str(_tmp / "products.json")
os.environ["DB_PATH"] = str(_tmp / "store.db")
os.environ.pop("DATABASE_URL", None)  # tests always use SQLite
os.environ.pop("POSTGRES_URL", None)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Build products.json from the fake folders (also exercises the sync script).
from scripts.sync_catalog import sync  # noqa: E402

sync(_products, _tmp / "products.json")

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def h():
    import uuid

    return {"X-Client-Id": "test-" + uuid.uuid4().hex[:12]}
