from collections.abc import AsyncIterator
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from .config import get_settings


def async_database_url(url: str) -> str:
    """Accept a provider's plain Postgres URL (Neon, Render) and make it asyncpg-ready.

    asyncpg takes `ssl=` instead of libpq's `sslmode=` and rejects `channel_binding`.
    """
    parts = urlsplit(url)
    if not parts.scheme.startswith("postgres"):
        return url
    query = dict(parse_qsl(parts.query))
    query.pop("channel_binding", None)
    if "sslmode" in query:
        query["ssl"] = query.pop("sslmode")
    return urlunsplit(("postgresql+asyncpg", parts.netloc, parts.path, urlencode(query), parts.fragment))


def engine_options(url: str) -> dict:
    """Neon's pooled host (-pooler) runs PgBouncer, which can't keep asyncpg's prepared statements."""
    if "-pooler" in url:
        return {"connect_args": {"statement_cache_size": 0, "prepared_statement_cache_size": 0}}
    return {}


_url = async_database_url(get_settings().database_url)
engine = create_async_engine(_url, pool_pre_ping=True, pool_recycle=300, **engine_options(_url))
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


async def get_session() -> AsyncIterator[AsyncSession]:
    async with SessionLocal() as session:
        yield session
