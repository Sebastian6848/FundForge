from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from math import isfinite


@dataclass(frozen=True)
class NavPoint:
    date: str
    nav: float


def nav_point(item: dict) -> NavPoint | None:
    if not isinstance(item, dict):
        return None
    day = item.get("date") or item.get("navDate") or item.get("trade_date")
    value = item.get("net_worth")
    if value is None:
        value = item.get("nav")
    try:
        day = date.fromisoformat(str(day).replace("/", "-").split("T")[0].split(" ")[0]).isoformat()
        nav = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if isfinite(nav) and nav > 0:
        return NavPoint(day, nav)
    return None


def normalize_nav_points(raw_points: Iterable[dict]) -> list[NavPoint]:
    """Keep the last valid positive observation on each trading day."""
    by_day = {}
    for item in raw_points or ():
        point = nav_point(item)
        if point:
            by_day[point.date] = point
    return [by_day[day] for day in sorted(by_day)]
