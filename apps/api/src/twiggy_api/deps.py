"""FastAPI dependencies: one transaction per request, bearer auth."""
from __future__ import annotations

from collections.abc import AsyncIterator

from fastapi import Depends, Header
from sqlalchemy.ext.asyncio import AsyncSession

from .auth import user_from_token
from .db import SessionLocal
from .errors import TwiggyError
from .models import User


async def tx() -> AsyncIterator[AsyncSession]:
    async with SessionLocal() as session, session.begin():
        yield session


# scope="function" commits before the response is sent. FastAPI's default runs the commit afterwards, so a
# client could use a new token before its user was saved, or be told "ok" about a write that then failed.
DB = Depends(tx, scope="function")


def bearer(authorization: str | None) -> str:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise TwiggyError("unauthorized", "Missing bearer token.", status=401)
    return authorization.split(" ", 1)[1].strip()


async def current_user(authorization: str | None = Header(default=None),
                       session: AsyncSession = DB) -> User:
    return await user_from_token(session, bearer(authorization))


CURRENT_USER = Depends(current_user, scope="function")
