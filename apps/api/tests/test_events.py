"""Live tracking stream: emits on status change and ends at a terminal status."""
from __future__ import annotations

import json

from twiggy_api.errors import TwiggyError
from twiggy_api.events import order_events
from twiggy_api.schemas import OrderOut


def _order(status: str) -> OrderOut:
    return OrderOut.model_construct(order_id="o1", status=status)


def _parse(chunks: list[str]) -> list[tuple[str, dict]]:
    out = []
    for c in chunks:
        if c.startswith(":"):
            continue
        lines = dict(line.split(": ", 1) for line in c.strip().split("\n"))
        out.append((lines["event"], json.loads(lines["data"])))
    return out


async def _collect(statuses: list[str]) -> list[tuple[str, dict]]:
    seq = iter(statuses)

    async def read() -> OrderOut:
        return _order(next(seq))

    return _parse([c async for c in order_events(read, tick=0, max_seconds=1)])


async def test_emits_only_on_change_and_ends_on_delivery() -> None:
    events = await _collect(["PLACED", "PLACED", "ACCEPTED", "PREPARING", "PREPARING", "DELIVERED"])
    assert [e for e, _ in events] == ["order", "order", "order", "order", "end"]
    assert [d.get("status") for _, d in events] == ["PLACED", "ACCEPTED", "PREPARING", "DELIVERED", "DELIVERED"]


async def test_ends_on_cancel() -> None:
    events = await _collect(["PLACED", "CANCELLED"])
    assert events[-1] == ("end", {"status": "CANCELLED"})


async def test_reports_errors_and_stops() -> None:
    async def read() -> OrderOut:
        raise TwiggyError("order_not_found", "No order", status=404)

    chunks = [c async for c in order_events(read, tick=0)]
    assert _parse(chunks)[0][0] == "error"
    assert len(chunks) == 1


async def test_stream_endpoint_rejects_foreign_order(client, token_for) -> None:
    res = await client.get("/api/orders/nope/events", headers=await token_for())
    assert res.status_code == 404
