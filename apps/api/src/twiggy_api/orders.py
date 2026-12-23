"""Order preview/confirmation, placement, tracking and cancellation.

The confirmation id is the only path to an order: place_order verifies in code
that it belongs to the caller, is unused, unexpired and matches the cart exactly.
"""
from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from . import cart as cart_svc
from . import rules
from .catalog import get_restaurant
from .config import get_settings
from .db import SessionLocal
from .errors import TwiggyError
from .models import ConfirmationWarning, Dish, Order, OrderConfirmation, User
from .schemas import CartLine, CartOut, OrderOut, PreviewOut

ACCEPT_AT_MIN = 1
PREPARE_AT_MIN = 2
CANCELLABLE = ("PLACED", "ACCEPTED")


# A preview only hands back an existing confirmation id if the user still has time to answer.
MIN_REUSE_TIME = timedelta(minutes=2)


def _now() -> datetime:
    return datetime.now(UTC)


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


async def preview(session: AsyncSession, user: User) -> PreviewOut:
    cart = await cart_svc.view(session, user)
    if not cart.items:
        raise TwiggyError("empty_cart", "Your cart is empty.", status=409)
    restaurant = await get_restaurant(session, cart.restaurant_id or "")
    if not rules.accepting_orders(restaurant.is_open, restaurant.open_hours,
                                  enforce_hours=get_settings().enforce_opening_hours):
        raise TwiggyError("restaurant_closed", f"{restaurant.name} is not taking orders right now.", status=409)
    for line in cart.items:  # profile may have changed since items were added
        dish = await session.get(Dish, line.dish_id)
        if dish is not None:
            cart_svc.check_dish_allowed(user, dish)
    s = get_settings()
    high_value = cart.total > s.high_value_threshold_inr
    over_budget = cart.total > user.budget
    conf = await _live_confirmation(session, user, cart)
    if conf is None:
        conf = OrderConfirmation(user_id=user.id, cart_hash=cart_svc.cart_hash(cart), total=cart.total,
                                 requires_high_value_ack=high_value,
                                 expires_at=_now() + timedelta(seconds=s.confirmation_ttl_seconds))
        session.add(conf)
        await session.flush()
    steps = ["Show this preview to the user and wait for an explicit 'yes' before calling place_order."]
    if high_value:
        steps.append(f"The total exceeds ₹{s.high_value_threshold_inr}: place_order will stop once and "
                     "ask you to confirm the amount with the user again.")
    if over_budget:
        steps.append(f"The total exceeds the user's budget of ₹{user.budget}: place_order will stop once and "
                     "ask you to get the user's approval for the amount.")
    return PreviewOut(confirmation_id=conf.id, expires_at=conf.expires_at, cart=cart,
                      deliver_to=user.address, requires_high_value_confirmation=high_value,
                      requires_over_budget_confirmation=over_budget, instructions=" ".join(steps))


async def _live_confirmation(session: AsyncSession, user: User, cart: CartOut) -> OrderConfirmation | None:
    """The unused confirmation already issued for exactly this cart, if it has enough time left.

    Reusing it makes preview idempotent. With a new id each time, an agent that previews on every turn
    restarts the "ask the user again" step and an over-budget or high-value order can never be placed.
    """
    return await session.scalar(
        select(OrderConfirmation)
        .where(OrderConfirmation.user_id == user.id, OrderConfirmation.used_at.is_(None),
               OrderConfirmation.cart_hash == cart_svc.cart_hash(cart),
               OrderConfirmation.expires_at > _now() + MIN_REUSE_TIME)
        .order_by(OrderConfirmation.expires_at.desc()).limit(1))


async def _valid_confirmation(session: AsyncSession, user: User, confirmation_id: str) -> OrderConfirmation:
    conf = await session.get(OrderConfirmation, confirmation_id.strip(), with_for_update=True)
    if conf is None or conf.user_id != user.id:
        raise TwiggyError("invalid_confirmation", "Unknown confirmation id. Call preview_order first.", status=409)
    if conf.used_at is not None:
        raise TwiggyError("confirmation_used", "This confirmation id was already used.", status=409)
    if _aware(conf.expires_at) <= _now():
        raise TwiggyError("confirmation_expired", "This confirmation id has expired. Call preview_order again.",
                          status=409)
    return conf


async def place(session: AsyncSession, user: User, confirmation_id: str, *,
                confirm_high_value: bool = False, confirm_over_budget: bool = False) -> OrderOut:
    conf = await _valid_confirmation(session, user, confirmation_id)
    cart = await cart_svc.view(session, user)
    if not cart.items or cart_svc.cart_hash(cart) != conf.cart_hash:
        raise TwiggyError("cart_changed", "The cart changed after the preview. Call preview_order again.",
                          status=409)
    await _require_second_confirmation(session, user, conf, cart, confirm_high_value, confirm_over_budget)
    restaurant = await get_restaurant(session, cart.restaurant_id or "")
    if not rules.accepting_orders(restaurant.is_open, restaurant.open_hours,
                                  enforce_hours=get_settings().enforce_opening_hours):
        raise TwiggyError("restaurant_closed", f"{restaurant.name} is not taking orders right now.", status=409)
    prep = max(d.prep_minutes for d in restaurant.dishes if d.id in {i.dish_id for i in cart.items})
    order = Order(user_id=user.id, restaurant_id=restaurant.id, confirmation_id=conf.id,
                  items=[line.model_dump() for line in cart.items], total=cart.total,
                  eta_min=cart.eta_minutes or prep, prep_min=prep, deliver_to=user.address)
    conf.used_at = _now()
    session.add(order)
    await cart_svc.clear(session, user)
    await session.flush()
    return _order_view(order, restaurant.name)


async def _require_second_confirmation(session: AsyncSession, user: User, conf: OrderConfirmation, cart: CartOut,
                                       confirm_high_value: bool, confirm_over_budget: bool) -> None:
    """High-value and over-budget orders need a second, separate confirmation, enforced here.

    A confirm_* flag is accepted only after place_order has already refused this confirmation id for
    that reason, so the agent must go back to the user once more with the amount.
    """
    s = get_settings()
    needed = {"high_value": (conf.requires_high_value_ack, confirm_high_value),
              "over_budget": (cart.over_budget, confirm_over_budget)}
    needed = {k: flag for k, (required, flag) in needed.items() if required}
    if not needed:
        return
    warned = set(await session.scalars(select(ConfirmationWarning.kind).where(
        ConfirmationWarning.confirmation_id == conf.id)))
    missing = [k for k, flag in needed.items() if not (flag and k in warned)]
    if not missing:
        return
    await _record_warnings(conf.id, [k for k in needed if k not in warned])
    reasons = {"high_value": f"it is above ₹{s.high_value_threshold_inr}",
               "over_budget": f"it is above the user's budget of ₹{user.budget}"}
    flags = " and ".join(f"confirm_{k}=true" for k in needed)
    raise TwiggyError(
        f"{missing[0]}_confirmation_required",
        f"The order was NOT placed. The total is ₹{cart.total} and {' and '.join(reasons[k] for k in needed)}. "
        f"The user's earlier yes does not cover this. Tell them the amount and ask them to confirm it again, "
        f"ending your reply with that question. Do not say the order is being placed. "
        f"Only after they say yes, call place_order "
        f"with the same confirmation_id and {flags}.",
        status=409, total=cart.total, required=list(needed))


async def _record_warnings(confirmation_id: str, kinds: list[str]) -> None:
    """Committed separately: the caller's transaction is rolled back by the error that follows."""
    if not kinds:
        return
    async with SessionLocal() as session, session.begin():
        for kind in kinds:
            await session.merge(ConfirmationWarning(confirmation_id=confirmation_id, kind=kind, warned_at=_now()))


def _milestones(order: Order) -> list[tuple[str, float]]:
    return [("PLACED", 0), ("ACCEPTED", ACCEPT_AT_MIN), ("PREPARING", PREPARE_AT_MIN),
            ("OUT_FOR_DELIVERY", PREPARE_AT_MIN + order.prep_min), ("DELIVERED", order.eta_min)]


def _order_view(order: Order, restaurant_name: str, now: datetime | None = None) -> OrderOut:
    """Status is derived from timestamps, so it survives restarts with no worker."""
    now = now or _now()
    speed = get_settings().sim_speed
    placed = _aware(order.placed_at)
    cutoff = _aware(order.cancelled_at) if order.cancelled_at else now
    elapsed_sim = (cutoff - placed).total_seconds() / 60 * speed
    reached = [(s, m) for s, m in _milestones(order) if elapsed_sim >= m]
    status = "CANCELLED" if order.cancelled_at else reached[-1][0]
    timeline = [{"status": s, "at": placed + timedelta(minutes=m / speed)} for s, m in reached]
    if order.cancelled_at:
        timeline.append({"status": "CANCELLED", "at": cutoff})
    return OrderOut(order_id=order.id, status=status, restaurant_id=order.restaurant_id,
                    restaurant_name=restaurant_name, items=[CartLine(**i) for i in order.items],
                    total=order.total, deliver_to=order.deliver_to, placed_at=placed,
                    eta_minutes=order.eta_min,
                    expected_delivery_at=placed + timedelta(minutes=order.eta_min / speed),
                    timeline=timeline)


async def _own_order(session: AsyncSession, user: User, order_id: str) -> Order:
    order = await session.get(Order, order_id.strip())
    if order is None or order.user_id != user.id:  # same error either way: no id probing
        raise TwiggyError("order_not_found", f"No order {order_id} on your account.", status=404)
    return order


async def track(session: AsyncSession, user: User, order_id: str) -> OrderOut:
    order = await _own_order(session, user, order_id)
    restaurant = await get_restaurant(session, order.restaurant_id)
    return _order_view(order, restaurant.name)


async def cancel(session: AsyncSession, user: User, order_id: str) -> OrderOut:
    order = await _own_order(session, user, order_id)
    restaurant = await get_restaurant(session, order.restaurant_id)
    current = _order_view(order, restaurant.name)
    if current.status not in CANCELLABLE:
        raise TwiggyError("not_cancellable", f"Order is {current.status}; it can only be cancelled while "
                          f"{' or '.join(CANCELLABLE)}.", status=409, status_now=current.status)
    order.cancelled_at = _now()
    await session.flush()
    return _order_view(order, restaurant.name)


async def history(session: AsyncSession, user: User, limit: int = 10) -> list[OrderOut]:
    orders = (await session.scalars(select(Order).where(Order.user_id == user.id)
                                    .order_by(Order.placed_at.desc()).limit(limit))).all()
    out = []
    for o in orders:
        r = await get_restaurant(session, o.restaurant_id)
        out.append(_order_view(o, r.name))
    return out
