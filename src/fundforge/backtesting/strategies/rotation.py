from __future__ import annotations

from fundforge.backtesting.execution import _buy, _rebalance_to_target
from fundforge.backtesting.parameters import _num
from fundforge.backtesting.strategies.base import _period_due


def _strategy_two_eight_rotation(
    index, point, points, state, trades, signals, fee_rate, params, ctx, ma_cache
):
    lookback = int(_num(params, "lookback_days", 20))
    strong_target = min(max(_num(params, "strong_target_percent", 80), 0), 100) / 100
    weak_target = min(max(_num(params, "weak_target_percent", 20), 0), 100) / 100
    switch_threshold = _num(params, "switch_threshold_percent", 1.5)
    frequency = params.get("frequency") or "weekly"
    if index < lookback:
        if index == 0:
            _buy(
                point.date,
                point.nav,
                state["cash"] * weak_target,
                state,
                trades,
                signals,
                fee_rate,
                "二八轮动防守底仓",
            )
        return

    if not _period_due(point.date, frequency, params, ctx):
        return

    past_nav = points[index - lookback].nav
    momentum = (point.nav - past_nav) / past_nav * 100 if past_nav else 0
    ma20 = ma_cache.get(20, [None] * (index + 1))[index]
    ma60 = ma_cache.get(60, [None] * (index + 1))[index]
    target = (
        strong_target
        if momentum >= switch_threshold and (ma60 is None or ma20 is None or ma20 >= ma60)
        else weak_target
    )
    reason = "二八轮动进攻" if target == strong_target else "二八轮动防守"
    _rebalance_to_target(point.date, point.nav, target, state, trades, signals, fee_rate, reason)
