from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .api import router
from .db import engine
from .errors import TwiggyError
from .mcp_server import build_mcp_app, mcp
from .seed import create_schema


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    await create_schema(engine)
    async with mcp.session_manager.run():
        yield


app = FastAPI(title="Twiggy Commerce API", version="0.1.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"],
                   expose_headers=["mcp-session-id"])
app.include_router(router)


@app.exception_handler(TwiggyError)
async def twiggy_error(_: Request, exc: TwiggyError) -> JSONResponse:
    return JSONResponse(status_code=exc.status, content=exc.to_dict())


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


# Mounted last so /api and /health win; serves Streamable HTTP at exactly /mcp.
app.mount("/", build_mcp_app())
