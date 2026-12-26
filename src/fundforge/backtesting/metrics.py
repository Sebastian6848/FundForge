from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from fundforge.core.nav import NavPoint


def _build_target_profit_summary(
    points: List[NavPoint],
    timeline: List[Dict[str, Any]],
    trades: List[Dict[str, Any]],
    capital: float,
    first_trade_date: Optional[str],
    last_trade_date: Optional[str],
    completed_cycles: int,
) -> Dict[str, Any]:
    final = timeline[-1]
    if first_trade_date and last_trade_date:
        days = max(
            (
                datetime.strptime(last_trade_date, "%Y-%m-%d")
                - datetime.strptime(first_trade_date, "%Y-%m-%d")
            ).days,
            0,
        )
    else:
        days = max(
            (
                datetime.strptime(points[-1].date, "%Y-%m-%d") - datetime.strptime(points[0].date, "%Y-%m-%d")
            ).days,
            0,
        )
    active_timeline = [item for item in timeline if item["invested"] > 0]
    invested_values = [item["invested"] for item in active_timeline] or [0]
    average_invested = sum(invested_values) / len(invested_values) if invested_values else 0
    total_return = final["return"]
    input_return_rate = total_return / average_invested * 100 if average_invested > 0 else 0
    plan_return_rate = total_return / capital * 100 if capital > 0 else 0
    years = days / 365.25 if days > 0 else 0
    input_annual = input_return_rate / years if years > 0 else 0
    plan_annual = plan_return_rate / years if years > 0 else 0
    buy_count = sum(1 for trade in trades if trade["type"] == "buy")
    sell_count = sum(1 for trade in trades if trade["type"] == "sell")
    return {
        "total_capital": round(capital, 2),
        "total_invested": round(final["invested"], 2),
        "final_value": round(final["value"], 2),
        "cash": round(final["cash"], 2),
        "total_asset": round(final["total_asset"], 2),
        "total_return": round(total_return, 2),
        "return_rate": round(input_return_rate, 2),
        "annual_return": round(input_annual, 2),
        "plan_return_rate": round(plan_return_rate, 2),
        "plan_annual_return": round(plan_annual, 2),
        "max_drawdown": _max_drawdown([item["total_asset"] for item in timeline]),
        "holding_days": days,
        "max_cost": round(max(invested_values) if invested_values else 0, 2),
        "average_invested": round(average_invested, 2),
        "capital_usage_rate": round(average_invested / capital * 100, 2) if capital > 0 else 0,
        "buy_count": buy_count,
        "sell_count": sell_count,
        "investment_count": buy_count,
        "trade_count": len(trades),
        "completed_cycles": completed_cycles,
        "fee": round(sum(trade["fee"] for trade in trades), 2),
    }


def _max_drawdown(values: List[float]) -> float:
    if not values:
        return 0
    peak = values[0]
    drawdown = 0
    for value in values:
        peak = max(peak, value)
        if peak > 0:
            drawdown = min(drawdown, (value - peak) / peak * 100)
    return round(drawdown, 2)


def _build_summary(
    points: List[NavPoint], timeline: List[Dict[str, Any]], trades: List[Dict[str, Any]], capital: float
) -> Dict[str, Any]:
    final = timeline[-1]
    start = datetime.strptime(points[0].date, "%Y-%m-%d")
    end = datetime.strptime(points[-1].date, "%Y-%m-%d")
    days = max((end - start).days, 0)
    invested_values = [item["invested"] for item in timeline]
    asset_values = [item["total_asset"] for item in timeline]
    average_invested = sum(invested_values) / len(invested_values) if invested_values else 0
    capital_usage = average_invested / capital * 100 if capital > 0 else 0
    return_rate = final["return_rate"]
    annual_return = 0
    if days > 0 and return_rate > -100:
        annual_return = ((1 + return_rate / 100) ** (365.25 / days) - 1) * 100

    peak = asset_values[0] if asset_values else 0
    max_drawdown = 0
    for value in asset_values:
        peak = max(peak, value)
        if peak > 0:
            max_drawdown = min(max_drawdown, (value - peak) / peak * 100)

    buy_count = sum(1 for trade in trades if trade["type"] == "buy")
    sell_count = sum(1 for trade in trades if trade["type"] == "sell")
    return {
        "total_capital": round(capital, 2),
        "total_invested": round(final["invested"], 2),
        "final_value": round(final["value"], 2),
        "cash": round(final["cash"], 2),
        "total_asset": round(final["total_asset"], 2),
        "total_return": round(final["return"], 2),
        "return_rate": round(return_rate, 2),
        "annual_return": round(annual_return, 2),
        "max_drawdown": round(max_drawdown, 2),
        "holding_days": days,
        "max_cost": round(max(invested_values) if invested_values else 0, 2),
        "average_invested": round(average_invested, 2),
        "capital_usage_rate": round(capital_usage, 2),
        "buy_count": buy_count,
        "sell_count": sell_count,
        "investment_count": buy_count,
        "trade_count": len(trades),
        "fee": round(sum(trade["fee"] for trade in trades), 2),
    }
