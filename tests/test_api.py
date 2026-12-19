CUSTOMER = {
    "name": "Asha Rao",
    "email": "asha@example.com",
    "phone": "9876543210",
    "addressLine1": "12 MG Road",
    "city": "Bengaluru",
    "state": "Karnataka",
    "pincode": "560001",
}


def test_catalog_scanned_from_folders(client):
    r = client.get("/api/products")
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 3
    ids = [p["id"] for p in body["items"]]
    assert ids == ["dress-001", "dress-002", "dress-010"]  # natural sort
    p = body["items"][0]
    assert p["category"] == "DRESSES"
    assert len(p["images"]) == 2  # size chart excluded from photos
    assert p["sizeChartUrl"].endswith("size%20chart.jpeg")
    assert client.get(p["images"][0]).status_code == 200  # static media works


def test_filters_and_sort(client):
    assert client.get("/api/products?category=SALE").json()["total"] == 0
    assert client.get("/api/products?q=dress 10").json()["total"] == 1
    assert client.get("/api/products?plusSize=true").json()["total"] == 3
    assert client.get("/api/products?sort=bad").status_code == 422
    cats = [c["name"] for c in client.get("/api/categories").json()]
    assert cats == ["ALL", "NEW IN", "DRESSES", "SALE"]


def test_product_404_and_static_endpoints(client):
    assert client.get("/api/products/nope").status_code == 404
    assert len(client.get("/api/size-chart").json()) == 9
    assert client.get("/api/config").json()["freeShippingThreshold"] == 990
    assert client.get("/api/flash-sale").json()["secondsLeft"] > 0
    assert client.get("/api/health").json()["status"] == "ok"


def test_client_id_required(client):
    assert client.get("/api/cart").status_code == 400


def test_cart_flow_with_promo(client, h):
    cart = client.get("/api/cart", headers=h).json()
    assert cart["items"] == [] and cart["total"] == 0

    r = client.post("/api/cart/items", headers=h, json={"productId": "dress-001", "size": "M"})
    assert r.status_code == 201
    r = client.post("/api/cart/items", headers=h, json={"productId": "dress-001", "size": "M"})
    cart = r.json()
    assert len(cart["items"]) == 1 and cart["items"][0]["quantity"] == 2  # merged
    assert cart["subtotal"] == 2998 and cart["shipping"] == 0

    cart = client.put("/api/cart/promo", headers=h, json={"code": "elvora20"}).json()  # case-insensitive
    assert cart["discount"] == 600 and cart["total"] == 2398

    assert client.put("/api/cart/promo", headers=h, json={"code": "NOPE"}).status_code == 422
    assert client.post("/api/cart/items", headers=h, json={"productId": "dress-001", "size": "ZZ"}).status_code == 422

    line = cart["items"][0]["id"]
    cart = client.patch("/api/cart/items/{}".format(line), headers=h, json={"quantity": 0}).json()
    assert cart["items"] == [] and cart["itemCount"] == 0


def test_carts_are_isolated_per_client(client, h):
    client.post("/api/cart/items", headers=h, json={"productId": "dress-002", "size": "S"})
    other = {"X-Client-Id": "someone-else-123"}
    assert client.get("/api/cart", headers=other).json()["items"] == []
    line = client.get("/api/cart", headers=h).json()["items"][0]["id"]
    assert client.patch("/api/cart/items/{}".format(line), headers=other, json={"quantity": 5}).status_code == 404


def test_wishlist(client, h):
    assert client.post("/api/wishlist/dress-001/toggle", headers=h).json()["saved"] is True
    assert client.get("/api/wishlist", headers=h).json()["productIds"] == ["dress-001"]
    assert client.post("/api/wishlist/dress-001/toggle", headers=h).json()["saved"] is False
    assert client.put("/api/wishlist/missing", headers=h).status_code == 404


def test_checkout_creates_order_and_empties_cart(client, h):
    assert client.post("/api/orders/checkout", headers=h, json={"customer": CUSTOMER}).status_code == 409
    client.post("/api/cart/items", headers=h, json={"productId": "dress-010", "size": "L"})
    client.put("/api/cart/promo", headers=h, json={"code": "FIRST100"})

    bad = dict(CUSTOMER, pincode="12")
    assert client.post("/api/orders/checkout", headers=h, json={"customer": bad}).status_code == 422

    r = client.post("/api/orders/checkout", headers=h, json={"customer": CUSTOMER})
    assert r.status_code == 201
    order = r.json()
    assert order["id"].startswith("ELV-")
    assert order["subtotal"] == 1499 and order["discount"] == 100 and order["total"] == 1399
    assert client.get("/api/cart", headers=h).json()["items"] == []

    assert client.get("/api/orders/" + order["id"], headers=h).status_code == 200
    assert client.get("/api/orders/" + order["id"], headers={"X-Client-Id": "intruder-0001"}).status_code == 404
    assert len(client.get("/api/orders", headers=h).json()) == 1


def test_promo_validate_and_newsletter(client):
    ok = client.post("/api/promos/validate", json={"code": "FIRST100", "subtotal": 50}).json()
    assert ok["valid"] and ok["discount"] == 50
    assert client.post("/api/promos/validate", json={"code": "x"}).json()["valid"] is False
    r = client.post("/api/newsletter", json={"email": "a@b.co"})
    assert r.json()["promoCode"] == "ELVORA20"


def test_sync_is_idempotent_and_keeps_edits(tmp_path):
    import json

    from scripts.sync_catalog import sync

    photos = tmp_path / "productList" / "Top (3)"
    photos.mkdir(parents=True)
    (photos / "a.jpeg").write_bytes(b"x")
    meta = tmp_path / "products.json"
    assert sync(tmp_path / "productList", meta)["added"] == 1
    data = json.loads(meta.read_text())
    data["top-003"]["price"] = 777
    data["top-003"]["images"] = ["https://blob.example/a.jpeg"]  # as if uploaded
    meta.write_text(json.dumps(data))
    assert sync(tmp_path / "productList", meta)["added"] == 0
    kept = json.loads(meta.read_text())["top-003"]
    assert kept["price"] == 777 and kept["images"] == ["https://blob.example/a.jpeg"]
    assert kept["category"] == "TOPS"
