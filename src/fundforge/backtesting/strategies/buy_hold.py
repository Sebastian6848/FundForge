from __future__ import annotations

from fundforge.backtesting.execution import _buy
from fundforge.backtesting.parameters import _num


def _strategy_buy_hold(index, point, state, trades, signals, fee_rate, params):
    if index != 0:
        return
    amount = _num(params, "amount", state["cash"])
    _buy(point.date, point.nav, amount, state, trades, signals, fee_rate, "买入持有基准")
