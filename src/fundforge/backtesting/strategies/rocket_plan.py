from __future__ import annotations

import math

from fundforge.backtesting.execution import _buy
from fundforge.backtesting.parameters import _num
from fundforge.backtesting.strategies.base import _period_due


def _strategy_rocket_plan(index, point, state, trades, signals, fee_rate, params, ctx):
    base_amount = _num(params, "base_amount", 1000)
    trigger_percent = max(_num(params, "drop_trigger_percent", 5), 0.1)
    boost_factor = max(_num(params, "boost_factor", 1), 0)
    max_multiplier = max(_num(params, "max_multiplier", 5), 1)
    frequency = params.get("frequency") or "weekly"
    ctx["rocket_peak_nav"] = max(ctx.get("rocket_peak_nav") or point.nav, point.nav)

    if index == 0:
        if _buy(point.date, point.nav, base_amount, state, trades, signals, fee_rate, "火箭计划底仓"):
            ctx["last_buy_nav"] = point.nav
        return

    if not _period_due(point.date, frequency, params, ctx):
        return

    peak_nav = ctx.get("rocket_peak_nav") or point.nav
    drawdown = (peak_nav - point.nav) / peak_nav * 100 if peak_nav else 0
    if drawdown >= trigger_percent:
        stages = math.floor(drawdown / trigger_percent)
        multiplier = min(1 + stages * boost_factor, max_multiplier)
        reason = f"回撤{round(drawdown, 2)}%火箭加速"
    else:
        multiplier = 1
        reason = "火箭计划常规推进"
    if _buy(point.date, point.nav, base_amount * multiplier, state, trades, signals, fee_rate, reason):
        ctx["last_buy_nav"] = point.nav
