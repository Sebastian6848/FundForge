from __future__ import annotations

from fundforge.backtesting.execution import _buy, _sell
from fundforge.backtesting.parameters import _num
from fundforge.backtesting.strategies.base import _period_due


def _strategy_dynamic_balance(index, point, state, trades, signals, fee_rate, params, ctx):
    target_percent = min(max(_num(params, "target_fund_percent", 60), 0), 100) / 100
    threshold = max(_num(params, "rebalance_threshold_percent", 5), 0.1) / 100
    frequency = params.get("frequency") or "monthly"
    total_asset = state["cash"] + state["shares"] * point.nav
    if total_asset <= 0:
        return

    if index == 0:
        _buy(
            point.date,
            point.nav,
            total_asset * target_percent,
            state,
            trades,
            signals,
            fee_rate,
            "动态平衡建仓",
        )
        return

    if not _period_due(point.date, frequency, params, ctx):
        return

    fund_value = state["shares"] * point.nav
    current_percent = fund_value / total_asset
    target_value = total_asset * target_percent
    drift = current_percent - target_percent
    if drift > threshold:
        _sell(
            point.date,
            point.nav,
            (fund_value - target_value) / point.nav,
            state,
            trades,
            signals,
            fee_rate,
            "动态平衡卖出",
        )
    elif drift < -threshold:
        _buy(
            point.date, point.nav, target_value - fund_value, state, trades, signals, fee_rate, "动态平衡买入"
        )
