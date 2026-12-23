"""Server-Sent Events for live order tracking (G3).

Status is derived from timestamps, so the stream just re-reads the order on a short tick and
emits an event whenever the status changes. Each tick uses its own short transaction, so an
open stream never holds a database connection, and any API instance can serve any stream.
"""
from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator, Awaitable, Callable

from .db import SessionLocal
from .errors import TwiggyError
from .models import User
from .orders import track
from .schemas import OrderOut

TERMINAL = {"DELIVERED", "CANCELLED"}
TICK_SECONDS = 2.0
HEARTBEAT_EVERY_TICKS = 10
MAX_STREAM_SECONDS = 15 * 60

Reader = Callable[[], Awaitable[OrderOut]]


def sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, default=str)}\n\n"


def order_reader(user: User, order_id: str) -> Reader:
    async def read() -> OrderOut:
        async with SessionLocal() as session, session.begin():
            return await track(session, user, order_id)
    return read


async def order_events(read: Reader, tick: float = TICK_SECONDS,
                       max_seconds: float = MAX_STREAM_SECONDS) -> AsyncIterator[str]:
    """Yield an `order` event on every status change, then `end` once delivered or cancelled."""
    last_status: str | None = None
    ticks = 0
    max_ticks = int(max_seconds / tick) if tick > 0 else int(max_seconds * 100)
    while ticks <= max_ticks:
        try:
            order = await read()
        except TwiggyError as err:
            yield sse("error", err.to_dict())
            return
        if order.status != last_status:
            last_status = order.status
            yield sse("order", order.model_dump(mode="json"))
        if order.status in TERMINAL:
            yield sse("end", {"status": order.status})
            return
        ticks += 1
        if ticks % HEARTBEAT_EVERY_TICKS == 0:
            yield ": keep-alive\n\n"
        await asyncio.sleep(tick)
    yield sse("end", {"status": last_status, "reason": "timeout"})
