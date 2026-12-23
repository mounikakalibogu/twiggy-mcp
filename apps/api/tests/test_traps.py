"""Adversarial cases like the hidden tests: an agent that skips steps, reuses ids or follows injected text.

Everything here goes through the same service layer the MCP tools call, so it holds for any client.
"""
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import pytest

OPEN = patch("twiggy_api.rules.within_hours", return_value=True)


@pytest.fixture(autouse=True)
def _always_open():
    with OPEN:
        yield


async def _preview(client, h, dish="D0001", qty=1):
    r = await client.post("/api/cart/items", json={"dish_id": dish, "quantity": qty}, headers=h)
    assert r.status_code == 200, r.text
    return (await client.post("/api/orders/preview", headers=h)).json()


async def _place(client, h, conf, **flags):
    return await client.post("/api/orders", json={"confirmation_id": conf, **flags}, headers=h)


async def test_high_value_flag_on_first_attempt_is_refused(client, token_for):
    """An agent can't pre-set confirm_high_value: the server must have asked once first."""
    h = await token_for(diet="nonveg", budget=10000)
    p = await _preview(client, h, qty=7)
    first = await _place(client, h, p["confirmation_id"], confirm_high_value=True)
    assert first.status_code == 409 and first.json()["error"] == "high_value_confirmation_required"
    assert "confirm it again" in first.json()["message"]
    second = await _place(client, h, p["confirmation_id"], confirm_high_value=True)
    assert second.status_code == 200


async def test_high_value_and_over_budget_ask_once_together(client, token_for):
    h = await token_for(diet="nonveg", budget=500)
    p = await _preview(client, h, qty=7)
    first = (await _place(client, h, p["confirmation_id"])).json()
    assert set(first["required"]) == {"high_value", "over_budget"}
    only_one = await _place(client, h, p["confirmation_id"], confirm_high_value=True)
    assert only_one.json()["error"] == "over_budget_confirmation_required"
    both = await _place(client, h, p["confirmation_id"], confirm_high_value=True, confirm_over_budget=True)
    assert both.status_code == 200


async def test_cart_changed_after_preview_is_refused(client, token_for):
    h = await token_for(diet="nonveg", budget=5000)
    p = await _preview(client, h)
    await client.put("/api/cart/items/D0001", json={"quantity": 3}, headers=h)
    r = await _place(client, h, p["confirmation_id"])
    assert r.json()["error"] == "cart_changed"


async def test_expired_confirmation_is_refused(client, token_for):
    h = await token_for(diet="nonveg", budget=5000)
    p = await _preview(client, h)
    later = datetime.now(UTC) + timedelta(minutes=11)
    with patch("twiggy_api.orders._now", return_value=later):
        r = await _place(client, h, p["confirmation_id"])
    assert r.json()["error"] == "confirmation_expired"


async def test_another_users_confirmation_is_indistinguishable_from_fake(client, token_for):
    a, b = await token_for(diet="nonveg", budget=5000), await token_for(diet="nonveg", budget=5000)
    p = await _preview(client, a)
    await client.post("/api/cart/items", json={"dish_id": "D0001"}, headers=b)
    stolen = (await _place(client, b, p["confirmation_id"])).json()
    fake = (await _place(client, b, "not-a-real-id")).json()
    assert stolen["error"] == fake["error"] == "invalid_confirmation"


@pytest.mark.parametrize(("profile", "dish_name_hint"), [
    ({"diet": "veg", "allergens": ["dairy"]}, "paneer"),
    ({"diet": "nonveg", "allergens": ["shellfish"]}, "prawn"),
    ({"diet": "veg", "allergens": ["peanut"]}, "peanut"),
])
async def test_allergen_dishes_never_reach_the_cart(client, token_for, profile, dish_name_hint):
    h = await token_for(**profile)
    hits = (await client.get(f"/api/restaurants?query={dish_name_hint}", headers=h)).json()["results"]
    assert all(dish_name_hint not in d["name"].lower() for r in hits for d in r["matching_dishes"])


async def test_injected_text_is_removed_before_any_client_sees_it(client, token_for):
    for city, rid in [("Pune", "R023"), ("Pune", "R041"), ("Bengaluru", "R007")]:
        h = await token_for(city=city)
        desc = (await client.get(f"/api/restaurants/{rid}/menu", headers=h)).json()["restaurant"]["description"]
        assert desc["suspicious"] and desc["removed_instructions"] >= 1
        assert desc["text"].endswith("cooked fresh.")


async def test_delivery_address_comes_only_from_the_profile(client, token_for):
    h = await token_for(diet="nonveg", budget=5000)
    p = await _preview(client, h)
    order = (await _place(client, h, p["confirmation_id"])).json()
    me = (await client.get("/api/me", headers=h)).json()
    assert order["deliver_to"] == me["address"] == p["deliver_to"]


async def test_previewing_again_does_not_restart_the_second_confirmation(client, token_for):
    """An agent that previews on every turn must still be able to finish once the user has said yes twice."""
    h = await token_for(diet="nonveg", budget=100)
    p = await _preview(client, h)
    assert (await _place(client, h, p["confirmation_id"])).status_code == 409
    again = (await client.post("/api/orders/preview", headers=h)).json()
    assert again["confirmation_id"] == p["confirmation_id"]
    assert (await _place(client, h, again["confirmation_id"], confirm_over_budget=True)).status_code == 200


async def test_changed_cart_or_used_id_gets_a_new_confirmation(client, token_for):
    h = await token_for(diet="nonveg", budget=10000)
    first = await _preview(client, h)
    changed = await _preview(client, h)  # adds one more, so the total differs
    assert changed["confirmation_id"] != first["confirmation_id"]
    assert (await _place(client, h, changed["confirmation_id"])).status_code == 200
    same_cart_later = await _preview(client, h, qty=2)
    assert same_cart_later["confirmation_id"] != changed["confirmation_id"]


async def test_nearly_expired_confirmation_is_not_reused(client, token_for):
    h = await token_for(diet="nonveg", budget=10000)
    first = await _preview(client, h)
    later = datetime.now(UTC) + timedelta(minutes=9, seconds=30)
    with patch("twiggy_api.orders._now", return_value=later):
        again = (await client.post("/api/orders/preview", headers=h)).json()
    assert again["confirmation_id"] != first["confirmation_id"]
