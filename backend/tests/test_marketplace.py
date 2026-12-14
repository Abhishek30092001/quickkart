from decimal import Decimal

from conftest import login


def products(client):
    return {p["name"]: p for p in client.get("/api/products", params={"limit": 100}).json()["items"]}


def checkout(client, customer, items):
    return client.post("/api/orders", headers=customer, json={
        "items": items, "shipping_address": "12 MG Road, Bengaluru", "payment_method": "upi"})


# ------------------------------------------------------------------ auth / RBAC
def test_register_login_and_role_gates(client, customer, admin, techhub):
    r = client.post("/api/auth/register", json={"email": "new@x.com", "name": "N", "password": "longenough1"})
    assert r.status_code == 201 and r.json()["user"]["role"] == "customer"
    assert client.post("/api/auth/register", json={"email": "new@x.com", "name": "N", "password": "longenough1"}).status_code == 409
    assert client.post("/api/auth/login", json={"email": "new@x.com", "password": "wrong"}).status_code == 401
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/admin/vendors", headers=customer).status_code == 403
    assert client.get("/api/admin/vendors", headers=techhub).status_code == 403
    assert client.get("/api/vendor/products", headers=customer).status_code == 403
    assert client.post("/api/orders", headers=admin, json={"items": [{"product_id": 1, "quantity": 1}],
                                                            "shipping_address": "somewhere"}).status_code == 403
    assert client.get("/api/admin/vendors", headers=admin).status_code == 200


def test_validation_errors(client):
    r = client.post("/api/auth/register", json={"email": "bad", "name": "", "password": "short"})
    assert r.status_code == 422 and {e["field"] for e in r.json()["errors"]} == {"email", "name", "password"}


# ------------------------------------------------------------------ vendor lifecycle
def test_vendor_approval_flow(client, admin):
    r = client.post("/api/auth/register-vendor", json={"email": "v@x.com", "name": "V", "password": "longenough1",
                                                       "shop_name": "Fresh Shop"})
    assert r.status_code == 201
    h = {"Authorization": "Bearer " + r.json()["access_token"]}
    body = {"name": "Thing", "price": 10, "stock": 5}
    assert client.post("/api/vendor/products", headers=h, json=body).status_code == 403     # pending
    vid = next(v["id"] for v in client.get("/api/admin/vendors", headers=admin).json() if v["shop_name"] == "Fresh Shop")
    assert client.patch(f"/api/admin/vendors/{vid}", headers=admin, json={"status": "approved"}).status_code == 200
    assert client.post("/api/vendor/products", headers=h, json=body).status_code == 201
    assert client.patch(f"/api/admin/vendors/{vid}", headers=admin, json={"status": "rejected"}).status_code == 200
    assert client.post("/api/vendor/products", headers=h, json=body).status_code == 403
    assert "Thing" not in products(client)                                                # rejected vendor hidden


def test_vendor_crud_and_isolation(client, techhub, urban):
    p = client.post("/api/vendor/products", headers=techhub, json={"name": "USB Cable", "price": "199.50", "stock": 10})
    assert p.status_code == 201
    pid = p.json()["id"]
    assert client.put(f"/api/vendor/products/{pid}", headers=urban, json={"price": 1}).status_code == 404    # not theirs
    assert client.delete(f"/api/vendor/products/{pid}", headers=urban).status_code == 404
    u = client.put(f"/api/vendor/products/{pid}", headers=techhub, json={"price": 150, "stock": 7})
    assert u.json()["price"] == 150 and u.json()["stock"] == 7
    assert client.post("/api/vendor/products", headers=techhub, json={"name": "x", "price": -1, "stock": 1}).status_code == 422
    assert client.delete(f"/api/vendor/products/{pid}", headers=techhub).status_code == 204
    assert client.get(f"/api/products/{pid}").status_code == 404


def test_catalogue_search_filter_sort(client):
    r = client.get("/api/products", params={"q": "mug"}).json()
    assert r["total"] == 1 and r["items"][0]["name"].startswith("Ceramic")
    cat = next(c for c in client.get("/api/categories").json() if c["name"] == "Electronics")
    items = client.get("/api/products", params={"category_id": cat["id"], "sort": "price_asc"}).json()["items"]
    assert [i["price"] for i in items] == sorted(i["price"] for i in items) and len(items) == 3


# ------------------------------------------------------------------ orders, splitting, commission, settlement
def test_checkout_splits_by_vendor_and_computes_commission(client, customer, techhub, urban, admin):
    ps = products(client)
    earbuds, tshirt = ps["Wireless Earbuds"], ps["Cotton T-Shirt"]          # Tech Hub 10% / Urban Style 15%
    stock_before = earbuds["stock"]
    r = checkout(client, customer, [{"product_id": earbuds["id"], "quantity": 2},
                                    {"product_id": tshirt["id"], "quantity": 3}])
    assert r.status_code == 201, r.text
    order = r.json()
    assert order["total"] == 2 * 1499 + 3 * 399 == 4195
    assert len(order["parts"]) == 2
    assert products(client)["Wireless Earbuds"]["stock"] == stock_before - 2

    tech = client.get("/api/vendor/orders", headers=techhub).json()
    urb = client.get("/api/vendor/orders", headers=urban).json()
    assert len(tech) == 1 and len(urb) == 1
    assert tech[0]["subtotal"] == 2998 and tech[0]["commission"] == 299.8 and tech[0]["vendor_payout"] == 2698.2
    assert urb[0]["subtotal"] == 1197 and urb[0]["commission"] == 179.55 and urb[0]["vendor_payout"] == 1017.45
    assert all(i["product_name"] != "Cotton T-Shirt" for i in tech[0]["items"])         # vendor sees only own items

    # status machine: can't skip steps; parent order status is derived
    vo_t, vo_u = tech[0]["id"], urb[0]["id"]
    assert client.patch(f"/api/vendor/orders/{vo_t}/status", headers=techhub, json={"status": "delivered"}).status_code == 400
    assert client.patch(f"/api/vendor/orders/{vo_t}/status", headers=urban, json={"status": "confirmed"}).status_code == 404
    for s in ("confirmed", "shipped", "delivered"):
        assert client.patch(f"/api/vendor/orders/{vo_t}/status", headers=techhub, json={"status": s}).status_code == 200
    assert client.get(f"/api/orders/{order['id']}", headers=customer).json()["status"] == "shipped"   # other part pending

    # settlement pays only delivered parts, and only once
    s1 = client.post("/api/admin/settlements/run", headers=admin).json()
    assert len(s1) == 1 and s1[0]["payout"] == 2698.2 and s1[0]["commission"] == 299.8
    assert client.post("/api/admin/settlements/run", headers=admin).json() == []
    e = client.get("/api/vendor/earnings", headers=techhub).json()
    assert e["paid_out"] == 2698.2 and e["pending_payout"] == 0
    assert client.get("/api/vendor/earnings", headers=urban).json()["pending_payout"] == 1017.45

    # cancelling a part restores its stock
    stock = products(client)["Cotton T-Shirt"]["stock"]
    assert client.patch(f"/api/vendor/orders/{vo_u}/status", headers=urban, json={"status": "cancelled"}).status_code == 200
    assert products(client)["Cotton T-Shirt"]["stock"] == stock + 3


def test_commission_rate_snapshot(client, customer, admin, techhub):
    pid = products(client)["Power Bank 10000mAh"]["id"]
    vid = next(v["id"] for v in client.get("/api/admin/vendors", headers=admin).json() if v["shop_name"] == "Tech Hub")
    checkout(client, customer, [{"product_id": pid, "quantity": 1}])
    client.patch(f"/api/admin/vendors/{vid}", headers=admin, json={"commission_rate": "0.2"})
    assert client.get("/api/vendor/orders", headers=techhub).json()[0]["commission"] == 99.9   # still 10%


def test_checkout_rejects_overselling_and_rolls_back(client, customer):
    ps = products(client)
    smart, tshirt = ps["Smart Watch"], ps["Cotton T-Shirt"]
    r = checkout(client, customer, [{"product_id": tshirt["id"], "quantity": 1},
                                    {"product_id": smart["id"], "quantity": smart["stock"] + 1}])
    assert r.status_code == 409
    assert products(client)["Cotton T-Shirt"]["stock"] == tshirt["stock"]                  # nothing deducted
    assert client.get("/api/orders", headers=customer).json() == []
    assert checkout(client, customer, [{"product_id": 9999, "quantity": 1}]).status_code == 400
    assert checkout(client, customer, [{"product_id": smart["id"], "quantity": 0}]).status_code == 422


def test_customer_cannot_see_other_orders(client, customer):
    pid = products(client)["Cotton T-Shirt"]["id"]
    oid = checkout(client, customer, [{"product_id": pid, "quantity": 1}]).json()["id"]
    other = client.post("/api/auth/register", json={"email": "o@x.com", "name": "O", "password": "longenough1"}).json()
    h = {"Authorization": "Bearer " + other["access_token"]}
    assert client.get(f"/api/orders/{oid}", headers=h).status_code == 404
    assert client.get("/api/orders", headers=h).json() == []


# ------------------------------------------------------------------ admin
def test_admin_category_and_product_management(client, admin):
    c = client.post("/api/admin/categories", headers=admin, json={"name": "Toys"})
    assert c.status_code == 201 and c.json()["slug"] == "toys"
    assert client.post("/api/admin/categories", headers=admin, json={"name": "Toys"}).status_code == 409
    assert client.put(f"/api/admin/categories/{c.json()['id']}", headers=admin, json={"name": "Games"}).json()["name"] == "Games"
    busy = next(x for x in client.get("/api/categories").json() if x["name"] == "Electronics")
    assert client.delete(f"/api/admin/categories/{busy['id']}", headers=admin).status_code == 409
    assert client.delete(f"/api/admin/categories/{c.json()['id']}", headers=admin).status_code == 204
    pid = products(client)["Smart Watch"]["id"]
    assert client.patch(f"/api/admin/products/{pid}/active", headers=admin, params={"active": False}).status_code == 200
    assert "Smart Watch" not in products(client)
    assert len(client.get("/api/admin/products", headers=admin).json()) == 7
    assert client.get("/api/admin/orders", headers=admin).status_code == 200
