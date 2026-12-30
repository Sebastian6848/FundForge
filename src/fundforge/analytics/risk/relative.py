"""Common-date benchmark and long-only portfolio analytics."""

from datetime import date
from itertools import combinations
from math import fsum, isclose, isfinite, sqrt
from statistics import fmean, pstdev

from .core import levels, metadata, pct, ratio, returns, validate


def _aligned(series, as_of, basis, periods):
    validate(periods)
    data = {name: levels(rows, as_of, basis) for name, rows in series.items()}
    days = sorted(set.intersection(*(set(v) for v in data.values())))
    if len(days) < 3:
        raise ValueError("At least three common dates required")
    values = {k: [v[d] for d in days] for k, v in data.items()}
    samples = {k: metadata(days, v, basis, periods) for k, v in values.items()}
    meta = next(iter(samples.values())).copy()
    meta.update(
        extreme_dates={k: v["extreme_dates"] for k, v in samples.items()},
        alignment="common_dates",
        excluded_dates={k: len(v) - len(days) for k, v in data.items()},
    )
    return days, values, {k: returns(v) for k, v in values.items()}, meta


def _cov(a, b):
    ma, mb = fmean(a), fmean(b)
    return fmean((x - ma) * (y - mb) for x, y in zip(a, b))


def _corr(a, b):
    return ratio(_cov(a, b), pstdev(a) * pstdev(b))


def _regression(a, b, p, rf):
    beta = ratio(_cov(a, b), _cov(b, b))
    alpha = fmean(a) * p - rf - beta * (fmean(b) * p - rf) if beta is not None else None
    return {"beta": beta, "alpha": pct(alpha)}


def analyze_benchmark(
    points: list[dict],
    benchmark: list[dict],
    *,
    as_of: date | None = None,
    basis: str = "unit",
    periods_per_year: int = 252,
    risk_free_rate: float = 0.02,
    window: int = 60,
) -> dict:
    """输入同币种同口径净值和基准，年化 Alpha、跟踪误差、捕获率和区间收益差以百分数表示。"""
    p = periods_per_year
    validate(p, risk_free_rate)
    if window < 2:
        raise ValueError("window must be at least two")
    days, values, r, meta = _aligned({"asset": points, "benchmark": benchmark}, as_of, basis, p)
    a, b = r["asset"], r["benchmark"]
    active = [x - y for x, y in zip(a, b)]
    te = pstdev(active) * sqrt(p)
    corr = _corr(a, b)
    fit = _regression(a, b, p, risk_free_rate)
    x, y = values["asset"], values["benchmark"]

    def capture(sign):
        pairs = [(u, v) for u, v in zip(a, b) if sign * v > 0]
        return pct(ratio(fsum(u for u, v in pairs), fsum(v for u, v in pairs)))

    meta.update(window=window, risk_free_rate=risk_free_rate)
    return dict(
        methodology=meta,
        **fit,
        excess_return=pct(x[-1] / x[0] - y[-1] / y[0]),
        tracking_error=pct(te),
        information_ratio=ratio(fmean(active) * p, te),
        r_squared=corr**2 if corr is not None else None,
        active_win_rate=pct(sum(x > 0 for x in active) / len(active)),
        upside_capture=capture(1),
        downside_capture=capture(-1),
        treynor_ratio=ratio(fmean(a) * p - risk_free_rate, fit["beta"]),
        rolling=[
            dict(date=days[i], **_regression(a[i - window : i], b[i - window : i], p, risk_free_rate))
            for i in range(window, len(days))
        ],
    )


def concentration(weights):
    hhi = fsum(w * w for w in weights)
    return {
        "hhi": hhi,
        "effective_holdings": ratio(1, hhi),
        "top_10_weight": pct(fsum(sorted(weights, reverse=True)[:10])),
    }


def analyze_diversification(
    histories: dict[str, list[dict]],
    weights: dict[str, float],
    *,
    as_of: date | None = None,
    basis: str = "unit",
    periods_per_year: int = 252,
    window: int = 60,
) -> dict:
    """同币种净值与合计为 1 的非负权重。返回相关性、年化协方差、集中度及波动风险贡献。"""
    if (
        not weights
        or histories.keys() != weights.keys()
        or any(w < 0 or not isfinite(w) for w in weights.values())
        or not isclose(fsum(weights.values()), 1)
    ):
        raise ValueError("Matching nonnegative weights summing to one required")
    if window < 2:
        raise ValueError("window must be at least two")
    days, _, r, meta = _aligned(histories, as_of, basis, periods_per_year)
    meta.update(window=window, covariance_units="annual_decimal_squared", weights="constant")
    cov = {i: {j: _cov(a, b) * periods_per_year for j, b in r.items()} for i, a in r.items()}
    corr = {i: {j: _corr(a, b) for j, b in r.items()} for i, a in r.items()}
    product = {i: fsum(row[j] * weights[j] for j in weights) for i, row in cov.items()}
    vol = sqrt(max(0, fsum(weights[i] * product[i] for i in weights)))
    contributions = {}
    for i, w in weights.items():
        marginal = ratio(product[i], vol)
        component = marginal * w if marginal is not None else None
        contributions[i] = {
            "weight": w,
            "marginal": pct(marginal),
            "component": pct(component),
            "share": pct(ratio(component, vol)) if component is not None else None,
        }
    rolling = [
        {
            "left": i,
            "right": j,
            "values": [
                {"date": days[t], "correlation": _corr(r[i][t - window : t], r[j][t - window : t])}
                for t in range(window, len(days))
            ],
        }
        for i, j in combinations(r, 2)
    ]
    return dict(
        methodology=meta,
        correlation=corr,
        covariance=cov,
        rolling=rolling,
        volatility=pct(vol),
        risk_contribution=contributions,
        diversification_ratio=ratio(fsum(w * sqrt(cov[i][i]) for i, w in weights.items()), vol),
        **concentration(weights.values()),
    )


def stress_test_portfolio(
    amounts: dict[str, float],
    *,
    shocks: dict[str, float] | None = None,
    histories: dict[str, list[dict]] | None = None,
    start: date | None = None,
    end: date | None = None,
    basis: str = "unit",
) -> dict:
    """同币种期初金额。指定逐资产总冲击小数，或给出历史序列和精确起止日期进行买入持有回放。"""
    if not amounts or any(v < 0 or not isfinite(v) for v in amounts.values()) or not fsum(amounts.values()):
        raise ValueError("Positive portfolio value required")
    if histories is not None:
        if shocks is not None or not start or not end or start >= end or histories.keys() != amounts.keys():
            raise ValueError("Historical scenario requires matching assets, start < end and no shocks")
        shocks = {}
        for name, rows in histories.items():
            data = levels(rows, end, basis)
            if start.isoformat() not in data or end.isoformat() not in data:
                raise ValueError(f"{name}: missing scenario boundary observation")
            shocks[name] = data[end.isoformat()] / data[start.isoformat()] - 1
        scenario = {"method": "historical_buy_hold", "start": str(start), "end": str(end), "basis": basis}
    else:
        if (
            start
            or end
            or not shocks
            or amounts.keys() != shocks.keys()
            or any(x < -1 or not isfinite(x) for x in shocks.values())
        ):
            raise ValueError("Supply exactly one total return >= -1 per asset")
        scenario = {"method": "custom_asset_total_returns"}
    changes = {name: amounts[name] * x for name, x in shocks.items()}
    total = fsum(amounts.values())
    pnl = fsum(changes.values())
    return {
        "scenario": scenario,
        "initial_value": total,
        "final_value": total + pnl,
        "pnl": pnl,
        "return_pct": pct(pnl / total),
        "asset_pnl": changes,
        "shocks": shocks,
    }
