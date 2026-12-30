"""Compatibility summary for fund detail and comparison storage."""

from datetime import date

from .core import levels, metadata, months_before, pct, performance, rounded, underwater, validate

_METRICS = (
    "annual_return",
    "volatility",
    "sharpe_ratio",
    "legacy_sharpe_ratio",
    "calmar_ratio",
    "downside_deviation",
    "sortino_ratio",
    "omega_ratio",
    "win_rate",
    "payoff_ratio",
    "profit_factor",
    "cumulative_return",
)


def calculate_risk_metrics(
    net_worth_trend, *, as_of=None, periods_per_year=252, risk_free_rate=0.02, target_rate=0.0, basis="unit"
):
    validate(periods_per_year, risk_free_rate, target_rate)
    data = levels(net_worth_trend, as_of, basis)
    if len(data) < min(30, periods_per_year + 1):
        return None
    days = list(data)
    end = date.fromisoformat(as_of.isoformat()[:10] if as_of else days[-1])
    meta = metadata(days, list(data.values()), basis, periods_per_year)
    meta.update(
        risk_free_rate=risk_free_rate, target_rate=target_rate, drawdown="positive_magnitude", version=2
    )
    result = {"methodology": meta}
    for period, months in (("3m", 3), ("6m", 6), ("1y", 12), ("3y", 36), ("all", 0)):
        start = months_before(end, months).isoformat() if months else days[0]
        values = [v for d, v in data.items() if d >= start]
        dd = -min(underwater(values)) if len(values) >= 2 else None
        result[f"max_drawdown_{period}"] = rounded(pct(dd))
        if months in (12, 36):
            minimum = max(2, round(periods_per_year * months / 12 * 200 / 252))
            stats = (
                performance(values, periods_per_year, risk_free_rate, target_rate)
                if len(values) - 1 >= minimum
                else {}
            )
            for key in _METRICS:
                result[f"{key}_{period}"] = rounded(stats.get(key))
    return result


def fund_risk(points):
    """Use explicit ex-date distributions only, including on cache reads."""
    basis = (
        "reinvest" if any("cash_dividend" in row for row in points or () if isinstance(row, dict)) else "unit"
    )
    return calculate_risk_metrics(points, basis=basis) or {}
