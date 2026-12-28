"""One provider per leaderboard. Never join pages from different fund universes."""

import re

from fundforge.data.cleaning.rankings import CATEGORIES, PERIODS
from fundforge.data.cleaning.series import invalid, select
from fundforge.data.providers.eastmoney.api import eastmoney_page
from fundforge.data.providers.ths.api import supports_category as ths_supports
from fundforge.data.providers.ths.api import ths_page


def _page(provider, category, period, page, size, fresh):
    fetch = ths_page if provider == "ths" else eastmoney_page
    rows, total = fetch(category, period, page, size, fresh=fresh)
    if not rows or not all(re.fullmatch("[0-9]{6}", r["code"]) and r["name"] for r in rows):
        raise ValueError("Missing ranking data")
    if (
        len({r["code"] for r in rows}) != len(rows)
        or (page - 1) * size + len(rows) > total
        or len(rows) > size
    ):
        raise ValueError("Inconsistent ranking page")
    return dict(items=[dict(row, rank=(page - 1) * size + i) for i, row in enumerate(rows, 1)], total=total)


def rankings(
    category: str = "all", period: str = "1y", page: int = 1, page_size: int = 50, source: str = "auto",
    *, fresh: bool = False,
) -> dict:
    if category not in CATEGORIES or period not in PERIODS or source not in ("ths", "eastmoney", "auto"):
        raise invalid("Invalid fund category, period or source")
    if not (1 <= page <= 10000 and 1 <= page_size <= 500):
        raise invalid("Invalid ranking page or page size")
    if source == "ths" and not ths_supports(category):
        raise invalid("No THS ranking for this category")
    providers = ["eastmoney", "ths"] if source == "auto" else [source]
    result = select(
        [
            (name, lambda name=name: _page(name, category, period, page, page_size, fresh))
            for name in providers
            if name != "ths" or ths_supports(category)
        ],
        lambda data: data,
    )
    if result["success"]:
        block = result["data"]
        result.update(data=block["items"], total_count=block["total"])
    return dict(result, category=category, period=period, page=page, page_size=page_size)
