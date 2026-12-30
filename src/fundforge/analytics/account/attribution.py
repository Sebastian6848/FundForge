"""Ex-post allocation of actual account P&L and volatility by asset."""

from itertools import pairwise
from math import fsum
from statistics import fmean


def contributions(points, series, risk):
    """Covariance of each asset's return contribution with the total account return."""
    symbols = sorted({symbol for row in points for symbol in row["pnl"]})
    changes = [row["return_pct"] / 100 for row in series[1:]]
    mean = fmean(changes) if changes else 0
    centered = [r - mean for r in changes]
    square_sum = fsum(r * r for r in centered)
    bases = [prev["value"] or current["flow"] for prev, current in pairwise(series)]
    volatility = risk.get("volatility") if risk else None
    result = []
    for symbol in symbols:
        profit = [row["pnl"].get(symbol, 0) for row in points]
        share = None
        if risk and square_sum > 1e-24:
            share = (
                fsum(
                    pnl / base * deviation if base else 0
                    for pnl, base, deviation in zip(profit[1:], bases, centered, strict=True)
                )
                / square_sum
            )
        result.append(
            {
                "asset": symbol,
                "profit": fsum(profit),
                "ending_value": points[-1]["values"].get(symbol, 0),
                "risk_share": share * 100 if share is not None else None,
                "volatility_component": share * volatility
                if share is not None and volatility is not None
                else None,
            }
        )
    return sorted(result, key=lambda row: row["risk_share"] or 0, reverse=True)
