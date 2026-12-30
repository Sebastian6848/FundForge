from __future__ import annotations

from typing import Any, Dict, List


def _buy(
    date: str,
    nav: float,
    amount: float,
    state: Dict[str, float],
    trades: List[Dict[str, Any]],
    signals: List[Dict[str, Any]],
    fee_rate: float,
    reason: str,
) -> bool:
    amount = min(float(amount or 0), state["cash"])
    if amount <= 0 or nav <= 0:
        return False
    fee = amount * fee_rate
    actual = amount - fee
    shares = actual / nav
    state["cash"] -= amount
    state["shares"] += shares
    state["invested"] += amount
    state["fee"] += fee
    _append_trade(date, "buy", amount, fee, shares, nav, state, trades, reason)
    signals.append({"date": date, "type": "buy", "nav": round(nav, 4), "reason": reason})
    return True


def _sell(
    date: str,
    nav: float,
    shares: float,
    state: Dict[str, float],
    trades: List[Dict[str, Any]],
    signals: List[Dict[str, Any]],
    fee_rate: float,
    reason: str,
    *,
    lot_cost: float | None = None,
) -> bool:
    shares = min(float(shares or 0), state["shares"])
    if shares <= 0 or nav <= 0:
        return False
    gross = shares * nav
    fee = gross * fee_rate
    amount = gross - fee
    cost = state["invested"] * (shares / state["shares"]) if lot_cost is None else lot_cost
    state["invested"] = max(state["invested"] - cost, 0)
    state["shares"] -= shares
    state["cash"] += amount
    state["realized_cash"] += amount
    state["fee"] += fee
    _append_trade(date, "sell", amount, fee, -shares, nav, state, trades, reason)
    signals.append({"date": date, "type": "sell", "nav": round(nav, 4), "reason": reason})
    return True


def _append_trade(
    date: str,
    trade_type: str,
    amount: float,
    fee: float,
    share_delta: float,
    nav: float,
    state: Dict[str, float],
    trades: List[Dict[str, Any]],
    reason: str,
) -> None:
    market_value = state["shares"] * nav
    total_asset = state["cash"] + market_value
    total_return = total_asset - state.get("initial_capital", 0)
    trades.append(
        {
            "index": len(trades) + 1,
            "date": date,
            "type": trade_type,
            "type_label": "买入" if trade_type == "buy" else "卖出",
            "amount": round(amount, 2),
            "fee": round(fee, 2),
            "share_delta": round(share_delta, 4),
            "holding_shares": round(state["shares"], 4),
            "cost": round(state["invested"], 2),
            "nav": round(nav, 4),
            "acc_nav": round(nav, 4),
            "value": round(market_value, 2),
            "cash": round(state["cash"], 2),
            "total_asset": round(total_asset, 2),
            "return": round(total_return, 2),
            "status": reason,
        }
    )


def _rebalance_to_target(date, nav, target_percent, state, trades, signals, fee_rate, reason):
    total_asset = state["cash"] + state["shares"] * nav
    if total_asset <= 0:
        return False
    fund_value = state["shares"] * nav
    target_value = total_asset * target_percent
    diff = target_value - fund_value
    if abs(diff) < 1:
        return False
    if diff > 0:
        return _buy(date, nav, diff, state, trades, signals, fee_rate, reason)
    return _sell(date, nav, abs(diff) / nav, state, trades, signals, fee_rate, reason)
