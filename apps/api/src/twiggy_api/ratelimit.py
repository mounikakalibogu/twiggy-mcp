"""Small in-process sliding-window rate limiter for the account endpoints.

Per instance, which is enough for one API instance; the scale-out path is a Redis counter
(see ARCHITECTURE.md). Limits are generous so a test harness creating a token per task is never blocked.
"""
from __future__ import annotations

import time
from collections import defaultdict, deque
from collections.abc import Callable

from fastapi import Request

from .errors import TwiggyError


class SlidingWindow:
    def __init__(self, limit: int, window_s: float, clock: Callable[[], float] = time.monotonic) -> None:
        self.limit, self.window_s, self.clock = limit, window_s, clock
        self.hits: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str) -> bool:
        now = self.clock()
        q = self.hits[key]
        while q and now - q[0] >= self.window_s:
            q.popleft()
        if len(q) >= self.limit:
            return False
        q.append(now)
        return True


def client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def limit(name: str, per_minute: int) -> Callable[[Request], None]:
    window = SlidingWindow(per_minute, 60.0)

    def dependency(request: Request) -> None:
        if not window.allow(f"{name}:{client_ip(request)}"):
            raise TwiggyError("rate_limited", "Too many requests. Wait a minute and try again.", status=429)

    return dependency
