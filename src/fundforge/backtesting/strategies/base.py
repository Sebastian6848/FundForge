from __future__ import annotations

from datetime import datetime
from typing import Any, Dict

from fundforge.backtesting.parameters import _num


def _period_due(date_text: str, frequency: str, params: Dict[str, Any], ctx: Dict[str, Any]) -> bool:
    dt = datetime.strptime(date_text, "%Y-%m-%d")
    if frequency == "daily":
        return True
    if frequency == "weekly":
        target_weekday = int(_num(params, "weekday", _num(params, "investment_day", 0)))
        week_key = (dt.year, dt.isocalendar()[1])
        if dt.weekday() >= target_weekday and ctx.get("last_period_key") != ("w", week_key):
            ctx["last_period_key"] = ("w", week_key)
            return True
        return False
    month_key = (dt.year, dt.month)
    target_day = int(_num(params, "month_day", _num(params, "investment_day", 1)))
    if dt.day >= target_day and ctx.get("last_period_key") != ("m", month_key):
        ctx["last_period_key"] = ("m", month_key)
        return True
    return False
