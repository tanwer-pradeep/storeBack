"""End-to-end shopper journey, in the same order the storefront performs it:
browse -> search -> product detail -> wishlist -> bag -> promo -> checkout -> order history.

Run with `pytest tests/test_flow.py -s` to print every request/response, including the
exact payload the backend receives when the order is placed.
"""
import json
import os
import sqlite3

CUSTOMER = {
    "name": "Asha Rao",
    "email": "asha@example.com",
    "phone": "9876543210",
    "addressLine1": "12 MG Road",
    "addressLine2": "Near Metro Station",
    "city": "Bengaluru",
    "state": "Karnataka",
    "pincode": "560001",
}


class Journey:
    """Thin wrapper that performs a request, prints it, and returns the response."""

    def __init__(self, client, headers):
        self.client = client
        self.headers = headers
        self.n = 0

    def call(self, method, path, *, body=None, expect=200, auth=True):
        self.n += 1
        headers = self.headers if auth else {}
        resp = self.client.request(method, path, headers=headers, json=body)
        print("\n[{:02d}] {} {}".format(self.n, method, path))
        if auth:
            print("     X-Client-Id: {}".format(headers["X-Client-Id"]))
        if body is not None:
            print("     request body: {}".format(json.dumps(body, indent=2).replace("\n", "\n     ")))
        print("     -> {}".format(resp.status_code))
        assert resp.status_code == expect, resp.text
        return resp.json()


def test_full_shopper_journey(client, h):
    j = Journey(client, h)

    # 1. Storefront boot: config + navigation data
    config = j.call("GET", "/api/config", auth=False)
    assert config["freeShippingThreshold"] == 990 and config["shippingFee"] == 79
    cats = j.call("GET", "/api/categories", auth=False)
    assert [c["name"] for c in cats][0] == "ALL"

    # 2. Explore: list, search, suggestions, detail
    listing = j.call("GET", "/api/products?category=DRESSES&sort=price-asc", auth=False)
    assert listing["total"] >= 1
    product = listing["items"][0]
    assert j.call("GET", "/api/products?q=zzz-no-match", auth=False)["total"] == 0
    suggestions = j.call("GET", "/api/products/suggestions?q=dress&limit=5", auth=False)
    assert product["title"] in suggestions
    detail = j.call("GET", "/api/products/{}".format(product["id"]), auth=False)
    assert detail["id"] == product["id"] and detail["sizes"]
    size = "M" if "M" in detail["sizes"] else detail["sizes"][0]
    j.call("GET", "/api/products/does-not-exist", expect=404, auth=False)

    # 3. Save it to the wishlist, then confirm it is listed
    toggled = j.call("POST", "/api/wishlist/{}/toggle".format(product["id"]))
    assert toggled == {"productId": product["id"], "saved": True}
    wish = j.call("GET", "/api/wishlist")
    assert wish["productIds"] == [product["id"]]

    # 4. Bag: invalid size is rejected, valid adds merge into one line
    j.call("POST", "/api/cart/items", body={"productId": product["id"], "size": "NOPE"}, expect=422)
    add = {"productId": product["id"], "size": size, "quantity": 1}
    j.call("POST", "/api/cart/items", body=add, expect=201)
    cart = j.call("POST", "/api/cart/items", body=add, expect=201)
    assert len(cart["items"]) == 1 and cart["items"][0]["quantity"] == 2
    line = cart["items"][0]
    unit = product["price"]
    assert cart["subtotal"] == unit * 2

    cart = j.call("PATCH", "/api/cart/items/{}".format(line["id"]), body={"quantity": 3})
    assert cart["itemCount"] == 3 and cart["subtotal"] == unit * 3

    # 5. Promo: bad code rejected, good code applied (case-insensitive)
    j.call("PUT", "/api/cart/promo", body={"code": "NOPE"}, expect=422)
    cart = j.call("PUT", "/api/cart/promo", body={"code": "elvora20"})
    expected_discount = round(unit * 3 * 20 / 100)
    assert cart["promoCode"] == "ELVORA20" and cart["discount"] == expected_discount
    expected_total = unit * 3 - expected_discount + (0 if unit * 3 >= 990 else 79)
    assert cart["total"] == expected_total

    # 6. Checkout validation: the form's bad input comes back as per-field errors
    bad = dict(CUSTOMER, email="not-an-email", phone="123", pincode="12")
    r = client.post("/api/orders/checkout", headers=h, json={"customer": bad, "paymentMethod": "COD"})
    assert r.status_code == 422
    failed_fields = {e["loc"][-1] for e in r.json()["detail"]}
    assert {"email", "phone", "pincode"} <= failed_fields
    print("\n[--] checkout with bad form -> 422, field errors: {}".format(sorted(failed_fields)))
    # Only COD is accepted
    j.call("POST", "/api/orders/checkout", body={"customer": CUSTOMER, "paymentMethod": "CARD"}, expect=422)

    # 7. PLACE THE ORDER: this body + header is everything the backend receives.
    checkout_body = {"customer": CUSTOMER, "paymentMethod": "COD"}
    order = j.call("POST", "/api/orders/checkout", body=checkout_body, expect=201)
    print("     response: {}".format(json.dumps(order, indent=2).replace("\n", "\n     ")))

    assert order["id"].startswith("ELV-") and order["status"] == "CONFIRMED"
    assert order["paymentMethod"] == "COD"
    assert order["customer"]["email"] == CUSTOMER["email"]
    assert order["promoCode"] == "ELVORA20"
    assert order["subtotal"] == unit * 3
    assert order["discount"] == expected_discount
    assert order["total"] == expected_total
    assert order["items"][0]["productId"] == product["id"]
    assert order["items"][0]["quantity"] == 3
    assert order["items"][0]["unitPrice"] == unit  # price comes from the catalog, not the client

    # 8. The bag and promo are cleared; the order is in history and fetchable by id
    cart = j.call("GET", "/api/cart")
    assert cart["items"] == [] and cart["promoCode"] is None and cart["total"] == 0
    history = j.call("GET", "/api/orders")
    assert [o["id"] for o in history] == [order["id"]]
    assert j.call("GET", "/api/orders/{}".format(order["id"].lower()))["id"] == order["id"]
    j.call("POST", "/api/orders/checkout", body=checkout_body, expect=409)  # empty bag

    # 9. Another visitor cannot see this order
    other = Journey(client, {"X-Client-Id": h["X-Client-Id"] + "-other"})
    assert other.call("GET", "/api/orders") == []
    other.call("GET", "/api/orders/{}".format(order["id"]), expect=404)

    # 10. What was persisted (the row the order service wrote)
    con = sqlite3.connect(os.environ["DB_PATH"])
    con.row_factory = sqlite3.Row
    row = con.execute("SELECT * FROM orders WHERE id=?", (order["id"],)).fetchone()
    con.close()
    stored = dict(row)
    stored["customer"] = json.loads(stored["customer"])
    stored["items"] = json.loads(stored["items"])
    print("\n[db] orders row: {}".format(json.dumps(stored, indent=2).replace("\n", "\n     ")))
    assert stored["client_id"] == h["X-Client-Id"]
    assert stored["total"] == expected_total
    assert stored["customer"]["pincode"] == "560001"
