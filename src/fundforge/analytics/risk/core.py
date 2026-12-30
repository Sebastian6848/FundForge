"""Positive levels, decimal simple returns and nominal annual rates."""

from calendar import monthrange
from datetime import date
from itertools import pairwise
from math import isfinite, sqrt
from statistics import fmean, pstdev

from fundforge.core.nav import nav_point


def months_before(end, months):
    year, month = divmod(end.year * 12 + end.month - 1 - months, 12)
    return date(year, month + 1, min(end.day, monthrange(year, month + 1)[1]))


def levels(points, as_of=None, basis="unit"):
    if basis not in ("unit", "adjusted", "reinvest"):
        raise ValueError("basis must be unit, adjusted or reinvest")
    cutoff = as_of.isoformat()[:10] if as_of else None
    rows = {}
    for row in points or ():
        pt = nav_point(row)
        if pt and (not cutoff or pt.date <= cutoff):
            rows[pt.date] = (pt.nav, row.get("cash_dividend", 0))
    result = {}
    shares = 1.0
    for day, (nav, cash) in sorted(rows.items()):
        if basis == "reinvest" and result:
            if not isinstance(cash, (int, float)) or not isfinite(cash) or cash < 0:
                raise ValueError("cash_dividend must be non-negative cash per unit")
            shares *= 1 + cash / nav
        result[day] = shares * nav
    return result


def returns(values):
    changes = [b / a - 1 for a, b in pairwise(values)]
    if any(not isfinite(x * x) for x in changes):
        raise ValueError("Non-finite return or variance")
    return changes


def underwater(values):
    peak = 0
    for value in values:
        peak = max(peak, value)
        yield value / peak - 1 if peak else 0


def annualize(growth, years):
    if years <= 0 or growth < 0:
        return None
    try:
        value = growth ** (1 / years) - 1
        return value if isfinite(value * 100) else None
    except OverflowError:
        return None


def ratio(a, b):
    return a / b if a is not None and b is not None and abs(b) > 1e-12 else None


def pct(value):
    return value * 100 if value is not None else None


def rounded(value):
    return round(value, 2) if value is not None else None


def validate(periods, *rates):
    if type(periods) is not int or not 1 <= periods <= 366 or not all(map(isfinite, rates)):
        raise ValueError("Expected 1..366 periods per year and finite decimal rates")


def performance(values, periods=252, rf=0.02, target=0.0):
    validate(periods, rf, target)
    r = returns(values)
    growth = values[-1] / values[0]
    dd = min(underwater(values))
    annual = annualize(growth, len(r) / periods)
    vol = pstdev(r) * sqrt(periods) if len(r) >= 2 else None
    excess = [x - target / periods for x in r]
    downside = sqrt(fmean(min(x, 0) ** 2 for x in excess) * periods)
    gains = [x for x in r if x > 0]
    losses = [-x for x in r if x < 0]
    mean = fmean(r) * periods
    return {
        "cumulative_return": pct(growth - 1),
        "annual_return": pct(annual),
        "volatility": pct(vol),
        "max_drawdown": pct(dd),
        "sharpe_ratio": ratio(mean - rf, vol),
        "legacy_sharpe_ratio": ratio(annual - rf, vol) if annual is not None else None,
        "calmar_ratio": ratio(annual, -dd),
        "downside_deviation": pct(downside),
        "sortino_ratio": ratio(mean - target, downside),
        "omega_ratio": ratio(sum(max(x, 0) for x in excess), sum(max(-x, 0) for x in excess)),
        "win_rate": pct(len(gains) / len(r)),
        "payoff_ratio": ratio(fmean(gains), fmean(losses)) if gains and losses else None,
        "profit_factor": ratio(sum(gains), sum(losses)),
    }


def sample(points, as_of, basis):
    data = levels(points, as_of, basis)
    if len(data) < 2:
        raise ValueError("At least two distinct valid dates required")
    return list(data), list(data.values())


def metadata(days, values, basis, periods):
    validate(periods)
    warnings = []
    if basis == "unit":
        warnings.append("单位净值未复权，分红和折算可能影响结果")
    if basis == "reinvest":
        warnings.append("仅按提供的每份现金分红再投资，未校验事件完整性或拆分")
    return {
        "start": days[0],
        "end": days[-1],
        "observations": len(days),
        "sample_count": len(days) - 1,
        "periods_per_year": periods,
        "basis": basis,
        "units": "percent_except_ratios",
        "extreme_dates": [d for d, x in zip(days[1:], returns(values)) if abs(x) > 0.5],
        "warnings": warnings,
    }
