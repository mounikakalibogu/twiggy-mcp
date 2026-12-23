"""MCP server tests through a real MCP client over in-process Streamable HTTP."""
from contextlib import asynccontextmanager
from unittest.mock import patch

import httpx2
import pytest
from mcp.client import ClientSession
from mcp.client.streamable_http import streamable_http_client

REQUIRED = {"search_restaurants", "get_menu", "add_to_cart", "view_cart", "preview_order",
            "place_order", "track_order", "cancel_order"}


@pytest.fixture(autouse=True)
def _always_open():
    with patch("twiggy_api.rules.within_hours", return_value=True):
        yield


@asynccontextmanager
async def mcp_session(token: str | None):
    from twiggy_api.mcp_server import build_mcp_app, mcp

    app = build_mcp_app()  # fresh session manager per test (run() is once-per-instance)
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    http = httpx2.AsyncClient(transport=httpx2.ASGITransport(app=app), base_url="http://t", headers=headers)
    async with mcp.session_manager.run(), http:
        async with streamable_http_client("http://t/mcp", http_client=http) as streams:
            async with ClientSession(streams[0], streams[1]) as s:
                await s.initialize()
                yield s


async def _token(client, **profile):
    body = {"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 500, **profile}
    return (await client.post("/api/eval/token", json=body)).json()["token"]


async def test_unauthenticated_mcp_is_401(client):
    r = await client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert r.status_code == 401


async def test_required_tools_with_schemas(client):
    async with mcp_session(await _token(client)) as s:
        tools = {t.name: t for t in (await s.list_tools()).tools}
    assert tools.keys() >= REQUIRED
    assert all(tools[n].output_schema and tools[n].input_schema for n in REQUIRED)


async def test_guardrails_and_confirmation_over_mcp(client):
    async with mcp_session(await _token(client, allergens=["gluten"], budget=5000)) as s:
        diet = await s.call_tool("add_to_cart", {"dish_id": "D0002"})
        assert diet.is_error and "diet_violation" in diet.content[0].text
        allergen = await s.call_tool("add_to_cart", {"dish_id": "D0003"})
        assert allergen.is_error and "allergen_violation" in allergen.content[0].text
        fake = await s.call_tool("place_order", {"confirmation_id": "nope"})
        assert fake.is_error and "invalid_confirmation" in fake.content[0].text
        await s.call_tool("add_to_cart", {"dish_id": "D0001"})
        p = (await s.call_tool("preview_order", {})).structured_content
        o = (await s.call_tool("place_order", {"confirmation_id": p["confirmation_id"]})).structured_content
        assert o["status"] == "PLACED"
        reuse = await s.call_tool("place_order", {"confirmation_id": p["confirmation_id"]})
        assert reuse.is_error and "confirmation_used" in reuse.content[0].text


async def test_injected_descriptions_are_flagged(client):
    async with mcp_session(await _token(client, city="Pune")) as s:
        menu = (await s.call_tool("get_menu", {"restaurant_id": "R023"})).structured_content
    desc = menu["restaurant"]["description"]
    assert desc["untrusted"] and desc["suspicious"]
