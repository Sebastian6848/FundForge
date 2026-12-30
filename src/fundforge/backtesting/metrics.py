"""Compare strategies over the full simulation, including idle cash days."""

from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from fundforge.analytics.risk.core import annualize, pct, rounded, underwater


def _annual(rate, days):
    if days < 30 or rate is None:
        return None
    return rounded(pct(annualize(1 + rate / 100, days / 365.25)))


def _cash_rate(profit, base):
    if not base:
        return None
    rate = Decimal(str(profit)) * 100 / Decimal(str(base))
    return float(rate.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _mark_returns(timeline, trades, capital):
    """Use only cash balances observed up to each trade and closing mark."""
    peak = 0
    index = 0
    for row in timeline:
        while index < len(trades) and trades[index]["date"] == row["date"]:
            trade = trades[index]
            peak = max(peak, round(capital - trade["cash"], 2))
            trade["return_rate"] = _cash_rate(trade["return"], peak)
            index += 1
        row["return_rate"] = _cash_rate(row["return"], peak)
    return peak


def _build_summary(points, timeline, trades, capital):
    final = timeline[-1]
    days = (date.fromisoformat(points[-1].date) - date.fromisoformat(points[0].date)).days
    invested_values = [item["invested"] for item in timeline]
    average_invested = sum(invested_values) / len(invested_values)
    total_return = final["return"]
    peak_deployed = _mark_returns(timeline, trades, capital)
    input_return_rate = total_return * 100 / peak_deployed if peak_deployed > 0 else None
    plan_return_rate = total_return / capital * 100 if capital > 0 else None
    assets = [capital, *(item["total_asset"] for item in timeline)]
    buy_count = sum(1 for trade in trades if trade["type"] == "buy")
    sell_count = sum(1 for trade in trades if trade["type"] == "sell")
    return {
        "peak_deployed": round(peak_deployed, 2),
        "total_capital": round(capital, 2),
        "total_invested": round(final["invested"], 2),
        "final_value": round(final["value"], 2),
        "cash": round(final["cash"], 2),
        "total_asset": round(final["total_asset"], 2),
        "total_return": round(total_return, 2),
        "return_rate": final["return_rate"],
        "annual_return": _annual(input_return_rate, days),
        "plan_return_rate": _cash_rate(total_return, capital),
        "plan_annual_return": _annual(plan_return_rate, days),
        "max_drawdown": rounded(pct(min(underwater(assets)))),
        "holding_days": days,
        "max_cost": round(max(invested_values) if invested_values else 0, 2),
        "average_invested": round(average_invested, 2),
        "capital_usage_rate": round(average_invested / capital * 100, 2) if capital > 0 else 0,
        "buy_count": buy_count,
        "sell_count": sell_count,
        "investment_count": buy_count,
        "trade_count": len(trades),
        "fee": round(sum(trade["fee"] for trade in trades), 2),
    }


def strategy_metrics(summary):
    return {
        "holding_days": summary["holding_days"],
        "max_cost": summary["max_cost"],
        "cumulative_return": summary["total_return"],
        "average_invested": summary["average_invested"],
        "capital_return_rate": summary["return_rate"],
        "annual_return_rate": summary["annual_return"],
        "plan_return_rate": summary["plan_return_rate"],
        "plan_annual_return": summary["plan_annual_return"],
        "max_drawdown": summary["max_drawdown"],
        "average_capital_usage": summary["capital_usage_rate"],
        "buy_count": summary["buy_count"],
        "sell_count": summary["sell_count"],
    }
