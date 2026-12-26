from __future__ import annotations

from fundforge.backtesting.execution import _buy, _sell
from fundforge.backtesting.parameters import _num
from fundforge.backtesting.strategies.base import _period_due


def _strategy_ma_timing(index, point, state, trades, signals, fee_rate, params, ctx, ma_cache):
    ma_days = int(_num(params, "ma_days", 20))
    base_amount = _num(params, "base_amount", 1000)
    buy_factor = _num(params, "below_ma_factor", 1.5)
    sell_percent = _num(params, "above_ma_sell_percent", 20) / 100
    frequency = params.get("frequency") or "weekly"
    ma = ma_cache.get(ma_days, [None] * (index + 1))[index]

    if ma is None:
        return
    if point.nav < ma and _period_due(point.date, frequency, params, ctx):
        _buy(
            point.date,
            point.nav,
            base_amount * buy_factor,
            state,
            trades,
            signals,
            fee_rate,
            f"低于MA{ma_days}加仓",
        )
    elif point.nav > ma and sell_percent > 0 and state["shares"] > 0:
        _sell(
            point.date,
            point.nav,
            state["shares"] * sell_percent,
            state,
            trades,
            signals,
            fee_rate,
            f"高于MA{ma_days}减仓",
        )
