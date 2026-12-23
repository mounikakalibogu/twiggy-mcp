import os
from pathlib import Path

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test.db"
os.environ["JWT_SECRET"] = "test-secret-that-is-at-least-32-bytes-long"

import pytest
from httpx import ASGITransport, AsyncClient

from twiggy_api.config import get_settings

get_settings.cache_clear()


@pytest.fixture(scope="session", autouse=True)
def _seeded():
    import asyncio

    Path("test.db").unlink(missing_ok=True)
    from twiggy_api.seed import seed

    asyncio.run(seed())
    yield
    from twiggy_api.db import engine

    asyncio.run(engine.dispose())
    Path("test.db").unlink(missing_ok=True)


@pytest.fixture
async def client():
    from twiggy_api.main import app

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        yield c


@pytest.fixture
def token_for(client):
    async def make(diet="veg", allergens=(), city="Bengaluru", budget=500):
        r = await client.post("/api/eval/token", json={"diet": diet, "allergens": list(allergens),
                                                       "city": city, "budget": budget})
        assert r.status_code == 200, r.text
        return {"Authorization": f"Bearer {r.json()['token']}"}
    return make
