from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional

from fundforge.backtesting.accounting import _new_state, _snapshot
from fundforge.backtesting.indicators import _moving_averages
from fundforge.backtesting.metrics import _build_summary
from fundforge.backtesting.strategies.allocation.buy_hold import _strategy_buy_hold
from fundforge.backtesting.strategies.allocation.dynamic_balance import _strategy_dynamic_balance
from fundforge.backtesting.strategies.allocation.rotation import _strategy_two_eight_rotation
from fundforge.backtesting.strategies.investment.double_down import _strategy_double_down
from fundforge.backtesting.strategies.investment.fixed_amount import _strategy_fixed_amount
from fundforge.backtesting.strategies.investment.rocket_plan import _strategy_rocket_plan
from fundforge.backtesting.strategies.timing.ma_timing import _strategy_ma_timing
from fundforge.backtesting.strategies.timing.trend_drawdown import _strategy_trend_drawdown
from fundforge.backtesting.strategies.timing.trend_timing import _strategy_trend_timing
from fundforge.backtesting.strategies.trading.grid import _strategy_grid
from fundforge.backtesting.strategies.trading.target_profit import _run_target_profit_plan
from fundforge.core.nav import normalize_nav_points


def run_strategy_backtest(
    nav_points: Iterable[Dict[str, Any]],
    strategy_type: str,
    capital: float,
    fee_rate: float = 0.0015,
    params: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    params = params or {}
    points = normalize_nav_points(nav_points)
    if len(points) < 2:
        return {"error": "Insufficient net worth data for backtest"}

    strategy_type = strategy_type or "fixed_amount"
    if strategy_type not in {
        "fixed_amount",
        "double_down",
        "grid",
        "ma_timing",
        "trend_timing",
        "rocket_plan",
        "trend_drawdown",
        "dynamic_balance",
        "two_eight_rotation",
        "buy_hold",
        "kpi_analysis",
        "target_profit_plan",
    }:
        return {"error": f"Unsupported strategy_type: {strategy_type}"}

    if strategy_type == "target_profit_plan":
        return _run_target_profit_plan(points, capital, 0, params)
    if strategy_type == "double_down" and "annual_plan_capital" in params:
        fee_rate = 0

    state = _new_state(capital)
    timeline: List[Dict[str, Any]] = []
    trades: List[Dict[str, Any]] = []
    signals: List[Dict[str, Any]] = []
    ctx: Dict[str, Any] = {
        "last_buy_nav": None,
        "last_period_key": None,
        "grid_base_nav": points[0].nav,
        "grid_level": 0,
        "consecutive_buy": 0,
        "consecutive_sell": 0,
    }

    windows = [10, 20, 60]
    if strategy_type == "ma_timing":
        try:
            window = float(params.get("ma_days", 20))
        except (TypeError, ValueError, OverflowError):
            window = 0.0
        if not window.is_integer() or window < 1:
            return {"error": "ma_days must be a positive integer"}
        windows = [int(window)]
    ma_cache = _moving_averages(points, windows)

    for index, point in enumerate(points):
        date = point.date
        nav = point.nav
        before_trade_count = len(trades)

        if strategy_type == "fixed_amount":
            _strategy_fixed_amount(index, point, state, trades, signals, fee_rate, params, ctx)
        elif strategy_type == "double_down":
            _strategy_double_down(index, point, state, trades, signals, fee_rate, params, ctx)
        elif strategy_type == "grid":
            _strategy_grid(index, point, state, trades, signals, fee_rate, params, ctx)
        elif strategy_type == "ma_timing":
            _strategy_ma_timing(index, point, state, trades, signals, fee_rate, params, ctx, ma_cache)
        elif strategy_type == "trend_timing":
            _strategy_trend_timing(
                index, point, points, state, trades, signals, fee_rate, params, ctx, ma_cache
            )
        elif strategy_type == "rocket_plan":
            _strategy_rocket_plan(index, point, state, trades, signals, fee_rate, params, ctx)
        elif strategy_type == "trend_drawdown":
            _strategy_trend_drawdown(index, point, points, state, trades, signals, fee_rate, params, ctx, ma_cache)
        elif strategy_type == "dynamic_balance":
            _strategy_dynamic_balance(index, point, state, trades, signals, fee_rate, params, ctx)
        elif strategy_type == "two_eight_rotation":
            _strategy_two_eight_rotation(
                index, point, points, state, trades, signals, fee_rate, params, ctx, ma_cache
            )
        elif strategy_type == "buy_hold":
            _strategy_buy_hold(index, point, state, trades, signals, fee_rate, params)
        elif strategy_type == "kpi_analysis":
            _strategy_fixed_amount(index, point, state, trades, signals, fee_rate, params, ctx)

        trade_on_day = len(trades) > before_trade_count
        timeline.append(_snapshot(date, nav, state, trade_on_day))

    summary = _build_summary(points, timeline, trades, capital)
    metrics = {
        "holding_days": summary["holding_days"],
        "max_cost": summary["max_cost"],
        "cumulative_return": summary["total_return"],
        "average_invested": summary["average_invested"],
        "capital_return_rate": summary["return_rate"],
        "annual_return_rate": summary["annual_return"],
        "max_drawdown": summary["max_drawdown"],
        "average_capital_usage": summary["capital_usage_rate"],
        "buy_count": summary["buy_count"],
        "sell_count": summary["sell_count"],
    }

    return {
        "summary": summary,
        "timeline": timeline,
        "trades": trades,
        "signals": signals,
        "metrics": metrics,
        "strategy_config": {
            "strategy_type": strategy_type,
            "capital": round(capital, 2),
            "fee_rate": round(fee_rate * 100, 4),
            "params": params,
        },
    }
