from __future__ import annotations

from typing import Any, Dict, List


def _new_state(capital: float) -> Dict[str, float]:
    capital = max(float(capital or 0), 0)
    return {
        "initial_capital": capital,
        "cash": capital,
        "shares": 0.0,
        "invested": 0.0,
        "fee": 0.0,
        "realized_cash": 0.0,
    }


def _snapshot(date: str, nav: float, state: Dict[str, float], trade_on_day: bool) -> Dict[str, Any]:
    value = state["shares"] * nav
    total_asset = state["cash"] + value
    total_return = total_asset - state["initial_capital"]
    invested = state["invested"]
    return {
        "date": date,
        "nav": round(nav, 4),
        "invested": round(invested, 2),
        "cash": round(state["cash"], 2),
        "shares": round(state["shares"], 4),
        "value": round(value, 2),
        "total_asset": round(total_asset, 2),
        "return": round(total_return, 2),
        "is_investment_day": trade_on_day,
        "status": "holding" if state["shares"] > 0 else "cash",
    }


def _target_profit_snapshot(
    date: str, nav: float, cash: float, lots: List[Dict[str, Any]], capital: float, traded: bool
) -> Dict[str, Any]:
    shares = sum(lot["shares"] for lot in lots)
    cost = sum(lot["cost"] for lot in lots)
    value = shares * nav
    total_asset = cash + value
    total_return = total_asset - capital
    return {
        "date": date,
        "nav": round(nav, 4),
        "invested": round(cost, 2),
        "cash": round(cash, 2),
        "shares": round(shares, 4),
        "value": round(value, 2),
        "total_asset": round(total_asset, 2),
        "return": round(total_return, 2),
        "is_investment_day": traded,
        "status": "holding" if shares > 0 else "cash",
    }
