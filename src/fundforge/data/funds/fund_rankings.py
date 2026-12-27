"""One provider per leaderboard. Never join pages from different fund universes."""

import re
from time import sleep

from fundforge.data.cleaning.rankings import CATEGORIES, PERIODS
from fundforge.data.cleaning.series import invalid, select
from fundforge.data.providers.eastmoney.api import eastmoney_page
from fundforge.data.providers.ths.api import supports_category as ths_supports
from fundforge.data.providers.ths.api import ths_page


def _page(provider, category, period, page, size):
    fetch = ths_page if provider == "ths" else eastmoney_page
    rows, total = fetch(category, period, page, size)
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
    category: str = "all", period: str = "1y", page: int = 1, page_size: int = 50, source: str = "auto"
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
            (name, lambda name=name: _page(name, category, period, page, page_size))
            for name in providers
            if name != "ths" or ths_supports(category)
        ],
        lambda data: data,
    )
    if result["success"]:
        block = result["data"]
        result.update(data=block["items"], total_count=block["total"])
    return dict(result, category=category, period=period, page=page, page_size=page_size)


def screening_fallback(category):
    first = rankings(category, page_size=500, source="ths" if ths_supports(category) else "eastmoney")
    if not first["success"] and ths_supports(category):
        first = rankings(category, page_size=500, source="eastmoney")
    if not first["success"]:
        raise ValueError("No screening ranking available")
    rows = {r["code"]: r for r in first["data"]}
    failed = []
    for page in range(2, (first["total_count"] + 499) // 500 + 1):
        sleep(0.2)
        result = rankings(category, page=page, page_size=500, source=first["source"])
        if not result["success"]:
            failed.append(page)
            if failed[-3:] == [page - 2, page - 1, page]:
                failed.extend(range(page + 1, (first["total_count"] + 499) // 500 + 1))
                break
        for row in result["data"]:
            rows.setdefault(row["code"], row)
    return dict(items=list(rows.values()), failedPages=failed, source=first["source"])
