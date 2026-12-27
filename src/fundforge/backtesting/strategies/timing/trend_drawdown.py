from __future__ import annotations

from fundforge.backtesting.execution import _buy, _sell
from fundforge.backtesting.parameters import _num
from fundforge.backtesting.strategies.base import _period_due


def _strategy_trend_drawdown(index, point, points, state, trades, signals, fee_rate, params, ctx, ma_cache):
    base_amount = _num(params, "base_amount", 1000)
    frequency = params.get("frequency") or "weekly"
    dip_trigger = _num(params, "dip_trigger_percent", 4)
    dip_factor = _num(params, "dip_factor", 1.6)
    sell_percent = _num(params, "risk_off_sell_percent", 12) / 100
    lookback = int(_num(params, "lookback_days", 20))

    if index < 20:
        if index == 0:
            _buy(point.date, point.nav, base_amount, state, trades, signals, fee_rate, "趋势策略底仓")
        return

    ma20 = ma_cache.get(20, [None] * (index + 1))[index]
    ma60 = ma_cache.get(60, [None] * (index + 1))[index]
    past_index = max(0, index - lookback)
    past_nav = points[past_index].nav
    trend_return = (point.nav - past_nav) / past_nav * 100 if past_nav else 0
    ctx["peak_nav"] = max(ctx.get("peak_nav") or point.nav, point.nav)
    peak_nav = ctx.get("peak_nav") or point.nav
    drawdown = (peak_nav - point.nav) / peak_nav * 100 if peak_nav else 0

    if ma20 is not None and ma60 is not None and ma20 < ma60 and trend_return < 0:
        if state["shares"] > 0 and sell_percent > 0:
            _sell(
                point.date,
                point.nav,
                state["shares"] * sell_percent,
                state,
                trades,
                signals,
                fee_rate,
                "风控减仓",
            )
        return

    if not _period_due(point.date, frequency, params, ctx):
        return

    if drawdown >= dip_trigger:
        _buy(
            point.date, point.nav, base_amount * dip_factor, state, trades, signals, fee_rate, "低位加仓"
        )
    elif trend_return >= 0:
        _buy(point.date, point.nav, base_amount, state, trades, signals, fee_rate, "顺势买入")
