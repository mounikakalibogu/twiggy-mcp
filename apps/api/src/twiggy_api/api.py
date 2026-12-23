"""REST endpoints for the Commerce API (Genie UI + required eval contract)."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from . import auth, cart, catalog, orders
from .deps import CURRENT_USER, DB
from .errors import TwiggyError
from .events import order_events, order_reader
from .models import User
from .ratelimit import limit
from .schemas import (
    CartOut,
    EvalTokenIn,
    LoginIn,
    MenuOut,
    OrderOut,
    PreviewOut,
    Profile,
    SearchOut,
    SignupIn,
    TokenOut,
)

router = APIRouter(prefix="/api")


@router.post("/eval/token", response_model=TokenOut, tags=["eval"], dependencies=[Depends(limit("eval_token", 120))])
async def eval_token(body: EvalTokenIn, session: AsyncSession = DB) -> TokenOut:
    """Required contract: create a fresh user with this profile and return an MCP bearer token."""
    user = await auth.create_user(session, Profile(**body.model_dump()))
    return TokenOut(token=auth.issue_token(user.id))


@router.post("/auth/signup", response_model=TokenOut, tags=["auth"], dependencies=[Depends(limit("signup", 20))])
async def signup(body: SignupIn, session: AsyncSession = DB) -> TokenOut:
    profile = Profile(**body.model_dump(exclude={"email", "password"}))
    user = await auth.create_user(session, profile, email=body.email, password=body.password)
    return TokenOut(token=auth.issue_token(user.id))


@router.post("/auth/login", response_model=TokenOut, tags=["auth"], dependencies=[Depends(limit("login", 20))])
async def login(body: LoginIn, session: AsyncSession = DB) -> TokenOut:
    from sqlalchemy import func, select

    user = await session.scalar(select(User).where(func.lower(User.email) == body.email.lower()))
    if user is None or not auth.verify_password(body.password, user.password_hash):
        raise TwiggyError("invalid_credentials", "Wrong email or password.", status=401)
    return TokenOut(token=auth.issue_token(user.id))


class MeOut(Profile):
    id: str
    email: str


@router.get("/me", response_model=MeOut, tags=["profile"])
async def me(user: User = CURRENT_USER) -> MeOut:
    return MeOut(id=user.id, email=user.email, name=user.name, diet=user.diet,
                 allergens=user.allergens, city=user.city, address=user.address, budget=user.budget)


@router.put("/me", response_model=MeOut, tags=["profile"])
async def update_me(body: Profile, user: User = CURRENT_USER,
                    session: AsyncSession = DB) -> MeOut:
    merged = await session.merge(user)
    await auth.apply_profile(session, merged, body)
    return await me(merged)


@router.get("/restaurants", response_model=SearchOut, tags=["catalog"])
async def search(query: str | None = None, cuisine: str | None = None, max_price: int | None = None,
                 min_rating: float | None = None, max_eta_minutes: int | None = None,
                 min_spice: int | None = None, max_spice: int | None = None,
                 open_now_only: bool = True, limit: int = 10,
                 user: User = CURRENT_USER, session: AsyncSession = DB) -> SearchOut:
    return await catalog.search(session, user, query=query, cuisine=cuisine, max_price=max_price,
                                min_rating=min_rating, max_eta_minutes=max_eta_minutes,
                                min_spice=min_spice, max_spice=max_spice,
                                open_now_only=open_now_only, limit=limit)


@router.get("/restaurants/{restaurant_id}/menu", response_model=MenuOut, tags=["catalog"])
async def menu(restaurant_id: str, user: User = CURRENT_USER,
               session: AsyncSession = DB) -> MenuOut:
    return await catalog.menu(session, user, restaurant_id)


class AddIn(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=1, le=50)
    replace_cart: bool = False


class SetQtyIn(BaseModel):
    quantity: int = Field(ge=0, le=50)


@router.get("/cart", response_model=CartOut, tags=["cart"])
async def get_cart(user: User = CURRENT_USER, session: AsyncSession = DB) -> CartOut:
    return await cart.view(session, user)


@router.post("/cart/items", response_model=CartOut, tags=["cart"])
async def add_item(body: AddIn, user: User = CURRENT_USER,
                   session: AsyncSession = DB) -> CartOut:
    return await cart.add(session, user, body.dish_id, body.quantity, body.replace_cart)


@router.put("/cart/items/{dish_id}", response_model=CartOut, tags=["cart"])
async def set_item(dish_id: str, body: SetQtyIn, user: User = CURRENT_USER,
                   session: AsyncSession = DB) -> CartOut:
    return await cart.set_quantity(session, user, dish_id, body.quantity)


@router.post("/orders/preview", response_model=PreviewOut, tags=["orders"])
async def preview(user: User = CURRENT_USER, session: AsyncSession = DB) -> PreviewOut:
    return await orders.preview(session, user)


class PlaceIn(BaseModel):
    confirmation_id: str
    confirm_high_value: bool = False
    confirm_over_budget: bool = False


@router.post("/orders", response_model=OrderOut, tags=["orders"])
async def place(body: PlaceIn, user: User = CURRENT_USER,
                session: AsyncSession = DB) -> OrderOut:
    return await orders.place(session, user, body.confirmation_id,
                              confirm_high_value=body.confirm_high_value,
                              confirm_over_budget=body.confirm_over_budget)


@router.get("/orders", response_model=list[OrderOut], tags=["orders"])
async def list_orders(user: User = CURRENT_USER,
                      session: AsyncSession = DB) -> list[OrderOut]:
    return await orders.history(session, user)


@router.get("/orders/{order_id}", response_model=OrderOut, tags=["orders"])
async def track(order_id: str, user: User = CURRENT_USER,
                session: AsyncSession = DB) -> OrderOut:
    return await orders.track(session, user, order_id)


@router.get("/orders/{order_id}/events", tags=["orders"])
async def order_stream(order_id: str, user: User = CURRENT_USER,
                       session: AsyncSession = DB) -> StreamingResponse:
    """Live tracking over Server-Sent Events: one `order` event per status change."""
    await orders.track(session, user, order_id)  # 404 before the stream opens
    return StreamingResponse(order_events(order_reader(user, order_id)), media_type="text/event-stream",
                             headers={"cache-control": "no-cache", "x-accel-buffering": "no"})


@router.post("/orders/{order_id}/cancel", response_model=OrderOut, tags=["orders"])
async def cancel(order_id: str, user: User = CURRENT_USER,
                 session: AsyncSession = DB) -> OrderOut:
    return await orders.cancel(session, user, order_id)
