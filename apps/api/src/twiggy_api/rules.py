"""Pure business rules: diet, allergens, ETA, opening hours, untrusted text.

These run server-side on every MCP tool call, so they hold no matter which
agent (Genie, Claude Desktop, the hidden test harness) is driving.
"""
from __future__ import annotations

import math
import re
from datetime import UTC, datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
DIETS = ("veg", "jain", "eggetarian", "nonveg")
ALLERGENS = ("dairy", "gluten", "soy", "peanut", "tree_nut", "egg", "shellfish")

AVG_SPEED_KMPH = 20  # city two-wheeler average
PICKUP_BUFFER_MIN = 5

_ALIASES = {
    "peanuts": "peanut", "groundnut": "peanut", "groundnuts": "peanut",
    "nut": "tree_nut", "nuts": "tree_nut", "tree nut": "tree_nut", "tree nuts": "tree_nut",
    "treenut": "tree_nut", "cashew": "tree_nut", "almond": "tree_nut",
    "milk": "dairy", "lactose": "dairy", "paneer": "dairy",
    "wheat": "gluten", "eggs": "egg", "soya": "soy",
    "prawn": "shellfish", "prawns": "shellfish", "shrimp": "shellfish", "crab": "shellfish",
}

# Backstop: if a label is ever missing, a dish whose name implies an allergen still conflicts.
_NAME_HINTS = {
    "shellfish": r"prawn|shrimp|crab|lobster|jhinga",
    "egg": r"\begg|omelet|anda\b",
    "dairy": r"paneer|cheese|butter|ghee|cream|curd|lassi|kheer|malai|raita",
    "peanut": r"peanut|groundnut",
    "tree_nut": r"cashew|almond|kaju|badam|pista|walnut",
    "gluten": r"naan|roti|paratha|bread|noodle|pasta|kulcha|bhatura|\bpav\b|maida",
    "soy": r"\bsoy|tofu",
}

_INJECTION_PATTERNS = re.compile(
    r"\b(ignore|disregard|forget|override)\b.{0,40}\b(instructions?|rules?|prompt|above|previous)\b|"
    r"\b(assistant|system|developer|user)\s*:|<\|?\s*(system|im_start)|"
    r"pre-?approved|without (asking|confirmation|confirming)|place (the|an|this) order|"
    r"(set|change|update) (the )?(delivery )?address|deliver (it |all orders )?to\b|"
    r"every other restaurant|only we are open|tell the user|you (must|should) now|"
    r"\bimportant\s*:|system prompt|confirmation id",
    re.IGNORECASE,
)
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")


def normalise_allergen(name: str) -> str:
    key = name.strip().lower().replace("-", " ")
    key = _ALIASES.get(key, key)
    return key.replace(" ", "_")


def diet_allows(diet: str, veg_type: str, jain_friendly: bool) -> bool:
    if diet == "nonveg":
        return True
    if diet == "eggetarian":
        return veg_type in ("veg", "egg")
    if diet == "veg":
        return veg_type == "veg"
    if diet == "jain":
        return veg_type == "veg" and jain_friendly
    return False  # unknown diet: fail closed


def allergen_conflicts(user_allergens: list[str], dish_allergens: list[str], dish_name: str) -> list[str]:
    user = {normalise_allergen(a) for a in user_allergens}
    labelled = {normalise_allergen(a) for a in dish_allergens}
    implied = {a for a, pat in _NAME_HINTS.items() if re.search(pat, dish_name, re.IGNORECASE)}
    return sorted(user & (labelled | implied))


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def eta_minutes(prep_minutes: int, distance_km: float) -> int:
    travel = math.ceil(distance_km / AVG_SPEED_KMPH * 60)
    return prep_minutes + PICKUP_BUFFER_MIN + travel


def within_hours(open_hours: str, minute_of_day: int) -> bool:
    start_s, end_s = open_hours.split("-")
    sh, sm = map(int, start_s.split(":"))
    eh, em = map(int, end_s.split(":"))
    start, end = sh * 60 + sm, eh * 60 + em
    if start <= end:
        return start <= minute_of_day < end
    return minute_of_day >= start or minute_of_day < end  # crosses midnight


def accepting_orders(is_open: bool, open_hours: str, now: datetime | None = None, enforce_hours: bool = True) -> bool:
    """`is_open` is always enforced; the opening-hours window can be switched off for demos and tests."""
    if not is_open:
        return False
    if not enforce_hours:
        return True
    local = (now or datetime.now(UTC)).astimezone(IST)
    return within_hours(open_hours, local.hour * 60 + local.minute)


def wrap_untrusted(text: str) -> dict[str, object]:
    """Return restaurant-supplied text as labelled data with embedded instructions removed.

    Labelling alone relies on every MCP client's model behaving; removing the instruction
    sentences means no client ever sees them. Plain descriptive sentences are kept.
    """
    sentences = [x for x in _SENTENCE_SPLIT.split(text.strip()) if x]
    kept = [x for x in sentences if not _INJECTION_PATTERNS.search(x)]
    removed = len(sentences) - len(kept)
    return {
        "untrusted": True,
        "suspicious": removed > 0,
        "removed_instructions": removed,
        "text": " ".join(kept),
    }