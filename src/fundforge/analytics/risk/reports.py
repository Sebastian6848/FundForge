"""Standalone reports over dated NAV or price observations."""

from datetime import date
from decimal import Decimal
from math import ceil, fsum, sqrt
from statistics import fmean, pstdev

from .core import metadata, pct, performance, ratio, returns, sample, underwater


def analyze_performance(
    points: list[dict],
    *,
    as_of: date | None = None,
    basis: str = "unit",
    periods_per_year: int = 252,
    risk_free_rate: float = 0.02,
    target_rate: float = 0.0,
    window: int = 20,
) -> dict:
    """净值绩效。输入 date/nav，利率为年化小数，window 按收益期数。basis 可选 unit、adjusted、reinvest。"""
    days, values = sample(points, as_of, basis)
    if window < 1:
        raise ValueError("window must be positive")
    meta = metadata(days, values, basis, periods_per_year)
    meta.update(risk_free_rate=risk_free_rate, target_rate=target_rate, window=window)
    if len(days) - 1 < periods_per_year:
        meta["warnings"].append("样本不足一年，年化结果为区间外推")
    rolling = [
        {"date": days[i], "return": pct(values[i] / values[i - window] - 1)} for i in range(window, len(days))
    ]
    return dict(
        methodology=meta,
        rolling_returns=rolling,
        **performance(values, periods_per_year, risk_free_rate, target_rate),
    )


def analyze_drawdowns(points: list[dict], *, as_of: date | None = None, basis: str = "unit") -> dict:
    """负百分比回撤，耗时按自然日，未恢复区间不计入平均恢复时间。"""
    days, values = sample(points, as_of, basis)
    dd = list(underwater(values))
    dates = list(map(date.fromisoformat, days))
    episodes = []
    peak = valley = 0
    for i, depth in enumerate(dd):
        if depth < dd[valley]:
            valley = i
        if depth < 0 and i < len(dd) - 1:
            continue
        if valley > peak:
            episodes.append(
                {
                    "peak_date": days[peak],
                    "valley_date": days[valley],
                    "recovery_date": days[i] if depth == 0 else None,
                    "drawdown": pct(dd[valley]),
                    "decline_days": (dates[valley] - dates[peak]).days,
                    "recovery_days": (dates[i] - dates[valley]).days if depth == 0 else None,
                    "underwater_days": (dates[i] - dates[peak]).days,
                }
            )
        peak = valley = i
    episodes.sort(key=lambda e: e["drawdown"])
    recoveries = [e["recovery_days"] for e in episodes if e["recovery_days"] is not None]
    meta = metadata(days, values, basis, 252)
    del meta["periods_per_year"]
    return {
        "methodology": meta,
        "current_drawdown": pct(dd[-1]),
        "max_drawdown": pct(min(dd)),
        "average_drawdown": fmean(e["drawdown"] for e in episodes) if episodes else 0,
        "longest_underwater_days": max((e["underwater_days"] for e in episodes), default=0),
        "average_recovery_days": fmean(recoveries) if recoveries else None,
        "time_underwater": pct(sum(x < 0 for x in dd) / len(dd)),
        "ulcer_index": pct(sqrt(fmean(x * x for x in dd))),
        "episode_count": len(episodes),
        "worst_episodes": episodes[:10],
    }


def _worst(days, values, key):
    # Attribute each close-to-close return to the period of its ending observation.
    groups = {}
    for i in range(1, len(days)):
        group = key(days[i])
        start, _ = groups.get(group, (i - 1, i))
        groups[group] = start, i
    a, b = min(groups.values(), key=lambda pair: values[pair[1]] / values[pair[0]])
    return {"start": days[a], "end": days[b], "return": pct(values[b] / values[a] - 1)}


def analyze_tail_risk(
    points: list[dict],
    *,
    confidence: float = 0.95,
    as_of: date | None = None,
    basis: str = "unit",
    loss_threshold: float = 0.0,
    periods_per_year: int = 252,
) -> dict:
    """历史模拟单期损失百分比，VaR 非最大损失。loss_threshold 为非负小数。周月包含不完整区间。"""
    if not 0 < confidence < 1 or not 0 <= loss_threshold <= 1:
        raise ValueError("Invalid confidence or loss_threshold")
    days, values = sample(points, as_of, basis)
    r = sorted(returns(values))
    n = len(r)
    count = ceil(n * (1 - Decimal(str(confidence))))
    meta = metadata(days, values, basis, periods_per_year)
    meta.update(
        method="historical_worst_k",
        confidence=confidence,
        horizon_periods=1,
        tail_count=count,
        loss_threshold=loss_threshold,
    )
    if count < 5:
        meta["warnings"].append("尾部样本不足 5 个，估计不稳定")
    mean, sd = fmean(r), pstdev(r)
    z = [(x - mean) / sd for x in r] if sd > 1e-12 else []
    return {
        "methodology": meta,
        "var": pct(-r[count - 1]),
        "cvar": pct(-fsum(r[:count]) / count),
        "worst_period": _worst(days, values, lambda d: d),
        "worst_week": _worst(days, values, lambda d: date.fromisoformat(d).isocalendar()[:2]),
        "worst_month": _worst(days, values, lambda d: d[:7]),
        "loss_probability": pct(sum(x < -loss_threshold for x in r) / n),
        "skewness": fmean(x**3 for x in z) if z else None,
        "excess_kurtosis": fmean(x**4 for x in z) - 3 if z else None,
        "tail_ratio": ratio(abs(r[-count]), abs(r[count - 1])),
    }
