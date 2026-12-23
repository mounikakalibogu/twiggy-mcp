"""Restaurant search and menus, personalised to the caller's diet/allergens/location."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from . import rules
from .config import get_settings
from .errors import TwiggyError
from .models import Dish, Restaurant, User
from .schemas import DishOut, MenuOut, RestaurantOut, SearchOut, UntrustedText

MAX_RESULTS = 20
DISHES_PER_RESULT = 5


def dish_view(dish: Dish, user: User, distance_km: float) -> DishOut:
    reasons: list[str] = []
    if not rules.diet_allows(user.diet, dish.veg_type, dish.jain_friendly):
        reasons.append(f"not suitable for {user.diet} diet")
    conflicts = rules.allergen_conflicts(user.allergens, dish.allergens, dish.name)
    if conflicts:
        reasons.append("contains your allergen(s): " + ", ".join(conflicts))
    return DishOut(
        id=dish.id, restaurant_id=dish.restaurant_id, name=dish.name, veg_type=dish.veg_type,
        jain_friendly=dish.jain_friendly, spice_level=dish.spice_level, allergens=list(dish.allergens),
        price=dish.price, prep_minutes=dish.prep_minutes, rating=dish.rating,
        eta_minutes=rules.eta_minutes(dish.prep_minutes, distance_km),
        safe_for_you=not reasons, blocked_reasons=reasons,
    )


def restaurant_view(r: Restaurant, user: User, now: datetime | None = None,
                    matching: list[DishOut] | None = None) -> RestaurantOut:
    distance = rules.haversine_km(user.lat or r.lat, user.lng or r.lng, r.lat, r.lng)
    min_prep = min((d.prep_minutes for d in r.dishes), default=0)
    return RestaurantOut(
        id=r.id, name=r.name, city=r.city, cuisine=r.cuisine, rating=r.rating,
        price_band=r.price_band, open_hours=r.open_hours,
        accepting_orders=rules.accepting_orders(r.is_open, r.open_hours, now,
                                                enforce_hours=get_settings().enforce_opening_hours),
        distance_km=round(distance, 1), min_eta_minutes=rules.eta_minutes(min_prep, distance),
        description=UntrustedText(**rules.wrap_untrusted(r.description)),
        matching_dishes=matching or [],
    )


def _dish_matches(d: DishOut, query: str | None, max_price: int | None, min_spice: int | None,
                  max_spice: int | None, max_eta: int | None, min_rating: float | None) -> bool:
    if not d.safe_for_you:
        return False
    if query and query.lower() not in d.name.lower():
        return False
    if max_price is not None and d.price > max_price:
        return False
    if min_spice is not None and d.spice_level < min_spice:
        return False
    if max_spice is not None and d.spice_level > max_spice:
        return False
    if max_eta is not None and d.eta_minutes > max_eta:
        return False
    return min_rating is None or d.rating >= min_rating


async def search(session: AsyncSession, user: User, *, query: str | None = None,
                 cuisine: str | None = None, max_price: int | None = None,
                 min_rating: float | None = None, max_eta_minutes: int | None = None,
                 min_spice: int | None = None, max_spice: int | None = None,
                 open_now_only: bool = True, limit: int = 10) -> SearchOut:
    """Restaurants in the user's city with dishes that are safe for them and match the filters.

    Diet and allergen filtering is always applied and cannot be turned off.
    """
    limit = max(1, min(limit, MAX_RESULTS))
    stmt = (select(Restaurant).options(selectinload(Restaurant.dishes))
            .where(func.lower(Restaurant.city) == user.city.lower()))
    if cuisine:
        stmt = stmt.where(func.lower(Restaurant.cuisine) == cuisine.strip().lower())
    restaurants = (await session.scalars(stmt)).all()
    now = datetime.now().astimezone()
    q = query.strip() if query else None
    results: list[RestaurantOut] = []
    for r in restaurants:
        view = restaurant_view(r, user, now)
        if open_now_only and not view.accepting_orders:
            continue
        if min_rating is not None and r.rating < min_rating:
            continue
        dishes = [dish_view(d, user, view.distance_km) for d in r.dishes]
        matches = [d for d in dishes if _dish_matches(d, q, max_price, min_spice, max_spice,
                                                      max_eta_minutes, None)]
        if not matches:
            continue
        matches.sort(key=lambda d: (-d.rating, d.price))
        results.append(view.model_copy(update={"matching_dishes": matches[:DISHES_PER_RESULT]}))
    results.sort(key=lambda v: (-v.rating, v.min_eta_minutes))
    filters = {"city": user.city, "diet": user.diet, "allergens_excluded": user.allergens,
               "query": q, "cuisine": cuisine, "max_price": max_price, "min_rating": min_rating,
               "max_eta_minutes": max_eta_minutes, "min_spice": min_spice, "max_spice": max_spice,
               "open_now_only": open_now_only}
    return SearchOut(results=results[:limit], applied_filters=filters)


async def get_restaurant(session: AsyncSession, restaurant_id: str) -> Restaurant:
    r = await session.scalar(select(Restaurant).options(selectinload(Restaurant.dishes))
                             .where(Restaurant.id == restaurant_id.strip().upper()))
    if r is None:
        raise TwiggyError("restaurant_not_found", f"No restaurant with id {restaurant_id}.", status=404)
    return r


async def menu(session: AsyncSession, user: User, restaurant_id: str) -> MenuOut:
    r = await get_restaurant(session, restaurant_id)
    view = restaurant_view(r, user)
    dishes = sorted((dish_view(d, user, view.distance_km) for d in r.dishes), key=lambda d: d.id)
    return MenuOut(restaurant=view, dishes=dishes)
