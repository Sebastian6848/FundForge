from __future__ import annotations

import math

from fundforge.backtesting.execution import _buy, _sell
from fundforge.backtesting.parameters import _num


def _strategy_grid(index, point, state, trades, signals, fee_rate, params, ctx):
    amount = _num(params, "base_amount", 1000)
    grid_step = max(_num(params, "grid_step_percent", 3), 0.1) / 100
    sell_profit = max(_num(params, "sell_profit_percent", 5), 0.1) / 100
    max_buy = int(_num(params, "max_consecutive_buy", 99))
    max_sell = int(_num(params, "max_consecutive_sell", 99))
    base_nav = ctx["grid_base_nav"]

    if index == 0 and params.get("start_condition", "immediate") == "immediate":
        if _buy(point.date, point.nav, amount, state, trades, signals, fee_rate, "网格底仓"):
            ctx["last_buy_nav"] = point.nav
        return

    level = math.floor((point.nav - base_nav) / (base_nav * grid_step))
    if level < ctx["grid_level"] and ctx["consecutive_buy"] < max_buy:
        if _buy(point.date, point.nav, amount, state, trades, signals, fee_rate, "跌破网格买入"):
            ctx["grid_level"] = level
            ctx["consecutive_buy"] += 1
            ctx["consecutive_sell"] = 0
            ctx["last_buy_nav"] = point.nav
    elif (
        state["shares"] > 0
        and ctx.get("last_buy_nav")
        and point.nav >= ctx["last_buy_nav"] * (1 + sell_profit)
        and ctx["consecutive_sell"] < max_sell
    ):
        sell_shares = min(state["shares"], amount / point.nav)
        if _sell(point.date, point.nav, sell_shares, state, trades, signals, fee_rate, "达到网格止盈"):
            ctx["grid_level"] = level
            ctx["consecutive_sell"] += 1
            ctx["consecutive_buy"] = 0
