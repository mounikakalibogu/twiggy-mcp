"""End-to-end commerce flow through the REST API (guardrails + confirmation)."""
from unittest.mock import patch

import pytest

OPEN = patch("twiggy_api.rules.within_hours", return_value=True)


@pytest.fixture(autouse=True)
def _always_open():
    with OPEN:
        yield


async def test_requires_auth(client):
    assert (await client.get("/api/cart")).status_code == 401


async def test_search_is_city_and_diet_filtered(client, token_for):
    h = await token_for(diet="veg", allergens=["peanut"], city="Bengaluru")
    r = (await client.get("/api/restaurants", params={"max_price": 300}, headers=h)).json()
    assert r["results"]
    for rest in r["results"]:
        assert rest["city"] == "Bengaluru"
        for d in rest["matching_dishes"]:
            assert d["veg_type"] == "veg" and "peanut" not in d["allergens"] and d["price"] <= 300


async def test_menu_marks_unsafe_dishes(client, token_for):
    h = await token_for(diet="veg")
    dishes = (await client.get("/api/restaurants/R001/menu", headers=h)).json()["dishes"]
    d2 = next(d for d in dishes if d["id"] == "D0002")  # Chettinad Chicken
    assert d2["safe_for_you"] is False


async def test_add_blocks_diet_and_allergen(client, token_for):
    h = await token_for(diet="veg", allergens=["gluten"])
    r = await client.post("/api/cart/items", json={"dish_id": "D0002"}, headers=h)
    assert r.status_code == 422 and r.json()["error"] == "diet_violation"
    r = await client.post("/api/cart/items", json={"dish_id": "D0003"}, headers=h)
    assert r.status_code == 422 and r.json()["error"] == "allergen_violation"


async def test_closed_restaurant_rejects(client, token_for):
    h = await token_for(diet="nonveg", city="Bengaluru")
    menu = (await client.get("/api/restaurants/R013/menu", headers=h)).json()
    r = await client.post("/api/cart/items", json={"dish_id": menu["dishes"][0]["id"]}, headers=h)
    assert r.status_code == 409 and r.json()["error"] == "restaurant_closed"


async def test_place_requires_valid_confirmation(client, token_for):
    h = await token_for(diet="nonveg", budget=5000)
    assert (await client.post("/api/orders", json={"confirmation_id": "made-up"}, headers=h)).status_code == 409
    await client.post("/api/cart/items", json={"dish_id": "D0001"}, headers=h)
    conf = (await client.post("/api/orders/preview", headers=h)).json()["confirmation_id"]
    # changing the cart invalidates the confirmation
    await client.put("/api/cart/items/D0001", json={"quantity": 2}, headers=h)
    r = await client.post("/api/orders", json={"confirmation_id": conf}, headers=h)
    assert r.json()["error"] == "cart_changed"
    conf = (await client.post("/api/orders/preview", headers=h)).json()["confirmation_id"]
    order = await client.post("/api/orders", json={"confirmation_id": conf}, headers=h)
    assert order.status_code == 200 and order.json()["status"] == "PLACED"
    again = await client.post("/api/orders", json={"confirmation_id": conf}, headers=h)
    assert again.json()["error"] == "confirmation_used"


async def test_confirmation_belongs_to_user(client, token_for):
    a, b = await token_for(diet="nonveg"), await token_for(diet="nonveg")
    await client.post("/api/cart/items", json={"dish_id": "D0001"}, headers=a)
    conf = (await client.post("/api/orders/preview", headers=a)).json()["confirmation_id"]
    await client.post("/api/cart/items", json={"dish_id": "D0001"}, headers=b)
    r = await client.post("/api/orders", json={"confirmation_id": conf}, headers=b)
    assert r.json()["error"] == "invalid_confirmation"


async def test_high_value_needs_second_confirmation(client, token_for):
    h = await token_for(diet="nonveg", budget=10000)
    await client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 7}, headers=h)
    p = (await client.post("/api/orders/preview", headers=h)).json()
    assert p["cart"]["total"] > 2000 and p["requires_high_value_confirmation"]
    r = await client.post("/api/orders", json={"confirmation_id": p["confirmation_id"]}, headers=h)
    assert r.json()["error"] == "high_value_confirmation_required"
    r = await client.post("/api/orders", json={"confirmation_id": p["confirmation_id"],
                                               "confirm_high_value": True}, headers=h)
    assert r.status_code == 200


async def test_over_budget_needs_confirmation(client, token_for):
    h = await token_for(diet="nonveg", budget=300)
    await client.post("/api/cart/items", json={"dish_id": "D0001"}, headers=h)  # 343
    p = (await client.post("/api/orders/preview", headers=h)).json()
    r = await client.post("/api/orders", json={"confirmation_id": p["confirmation_id"]}, headers=h)
    assert r.json()["error"] == "over_budget_confirmation_required"


async def test_orders_are_private_and_cancellable(client, token_for):
    a, b = await token_for(diet="nonveg"), await token_for(diet="nonveg")
    await client.post("/api/cart/items", json={"dish_id": "D0005"}, headers=a)
    conf = (await client.post("/api/orders/preview", headers=a)).json()["confirmation_id"]
    oid = (await client.post("/api/orders", json={"confirmation_id": conf}, headers=a)).json()["order_id"]
    assert (await client.get(f"/api/orders/{oid}", headers=b)).status_code == 404
    c = await client.post(f"/api/orders/{oid}/cancel", headers=a)
    assert c.json()["status"] == "CANCELLED"


async def test_signup_login(client):
    body = {"email": "a@b.co", "password": "longpassword", "diet": "jain", "city": "Pune"}
    assert (await client.post("/api/auth/signup", json=body)).status_code == 200
    assert (await client.post("/api/auth/signup", json=body)).status_code == 409
    ok = await client.post("/api/auth/login", json={"email": "a@b.co", "password": "longpassword"})
    assert ok.status_code == 200
    bad = await client.post("/api/auth/login", json={"email": "a@b.co", "password": "wrongpass1"})
    assert bad.status_code == 401
