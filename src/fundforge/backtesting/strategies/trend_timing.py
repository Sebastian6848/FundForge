from __future__ import annotations

from fundforge.backtesting.execution import _buy, _sell
from fundforge.backtesting.parameters import _num
from fundforge.backtesting.strategies.base import _period_due


def _strategy_trend_timing(index, point, points, state, trades, signals, fee_rate, params, ctx, ma_cache):
    lookback = int(_num(params, "lookback_days", 20))
    base_amount = _num(params, "base_amount", 1000)
    weak_factor = _num(params, "weak_trend_factor", 0.5)
    sell_percent = _num(params, "downtrend_sell_percent", 15) / 100
    frequency = params.get("frequency") or "weekly"
    if index < lookback:
        return

    past_nav = points[index - lookback].nav
    trend_return = (point.nav - past_nav) / past_nav * 100 if past_nav else 0
    ma20 = ma_cache.get(20, [None] * (index + 1))[index]
    ma60 = ma_cache.get(60, [None] * (index + 1))[index]
    uptrend = trend_return >= _num(params, "trend_threshold_percent", 2) and (
        ma60 is None or ma20 is None or ma20 >= ma60
    )
    downtrend = trend_return <= -abs(_num(params, "downtrend_threshold_percent", 2))

    if uptrend and _period_due(point.date, frequency, params, ctx):
        _buy(point.date, point.nav, base_amount, state, trades, signals, fee_rate, "趋势向上买入")
    elif downtrend:
        if state["shares"] > 0 and sell_percent > 0:
            _sell(
                point.date,
                point.nav,
                state["shares"] * sell_percent,
                state,
                trades,
                signals,
                fee_rate,
                "趋势转弱减仓",
            )
        elif _period_due(point.date, frequency, params, ctx):
            _buy(
                point.date,
                point.nav,
                base_amount * weak_factor,
                state,
                trades,
                signals,
                fee_rate,
                "弱趋势小额买入",
            )
