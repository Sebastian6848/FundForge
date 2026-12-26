from __future__ import annotations

from fundforge.backtesting.execution import _buy
from fundforge.backtesting.parameters import _num
from fundforge.backtesting.strategies.base import _period_due


def _strategy_fixed_amount(index, point, state, trades, signals, fee_rate, params, ctx):
    amount = _num(params, "amount", _num(params, "base_amount", 1000))
    if index == 0 and _num(params, "initial_amount", 0) > 0:
        _buy(
            point.date,
            point.nav,
            _num(params, "initial_amount", 0),
            state,
            trades,
            signals,
            fee_rate,
            "初始买入",
        )

    frequency = params.get("frequency") or params.get("investment_type") or "monthly"
    if frequency == "lump_sum":
        if index == 0:
            _buy(point.date, point.nav, amount, state, trades, signals, fee_rate, "一次性买入")
        return

    if _period_due(point.date, frequency, params, ctx):
        _buy(point.date, point.nav, amount, state, trades, signals, fee_rate, "定额计划")
