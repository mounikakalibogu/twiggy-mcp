from twiggy_api.ratelimit import SlidingWindow


def test_sliding_window_blocks_then_recovers():
    now = [0.0]
    w = SlidingWindow(2, 60, clock=lambda: now[0])
    assert w.allow("a") and w.allow("a")
    assert not w.allow("a")
    assert w.allow("b")
    now[0] = 61
    assert w.allow("a")


async def test_login_is_rate_limited(client):
    codes = [(await client.post("/api/auth/login", json={"email": "x@y.dev", "password": "wrongpass1"},
                                headers={"x-forwarded-for": "10.9.9.9"})).status_code for _ in range(22)]
    assert codes[0] == 401 and codes[-1] == 429
