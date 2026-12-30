"""Dated investor flows and close-of-day portfolio returns. Output rates are percentages."""

from collections import defaultdict
from datetime import date
from itertools import pairwise
from math import exp, expm1, fsum, isfinite


def _number(value):
    if type(value) not in (int, float) or not isfinite(value) or abs(value) > 1e30:
        raise ValueError("金额必须为有限数值")
    return value


def calculate_xirr(flows: list[dict]) -> dict:
    """投资者视角 date/amount，投入为负，回款为正，含期末市值。ACT/365 年化百分比。"""
    by_day = defaultdict(list)
    for row in flows:
        by_day[date.fromisoformat(row["date"])].append(_number(row["amount"]))
    data = [(d, fsum(parts)) for d, parts in sorted(by_day.items()) if fsum(parts)]
    if len({x > 0 for _, x in data}) < 2:
        return {"xirr": None, "reason": "需要不同日期的投入和回款"}
    terms = [((d - data[0][0]).days / 365, x) for d, x in data]

    # Solve for log(1+r). Scale all terms identically to prevent exponential overflow.
    def npv(z):
        anchor = terms[-1][0] if z < 0 else 0
        return fsum(x * exp((anchor - t) * z) for t, x in terms)

    changes = sum((x > 0) != (y > 0) for (_, x), (_, y) in pairwise(terms))
    grid = [-36, 36] if changes == 1 else [i / 100 for i in range(-3600, 3601, 2)]
    roots = []
    low = grid[0]
    left = npv(low)
    for high in grid[1:]:
        right = npv(high)
        if left == 0:
            roots.append(low)
        elif left * right < 0:
            a, b = low, high
            for _ in range(85):
                middle = (a + b) / 2
                if npv(middle) * left > 0:
                    a = middle
                else:
                    b = middle
            roots.append((a + b) / 2)
        if len(roots) > 1:
            return {"xirr": None, "reason": "现金流存在多个年化回报率解"}
        low, left = high, right
    if not roots:
        return {"xirr": None, "reason": "未找到可用的年化回报率解"}
    return {
        "xirr": 100 * expm1(roots[0]),
        "reason": "现金流多次变号，可能存在其他解" if changes > 1 else None,
    }


def calculate_twr(points: list[dict]) -> dict:
    """按日期递增的 date/value/flow。收盘后市值，外部净流入为正，首日无流水则按期初市值投入。返回百分比。"""
    if not points:
        raise ValueError("缺少账户估值")
    series = []
    investor = []
    previous = 0
    nav = 1.0
    for row in points:
        day = date.fromisoformat(row["date"]).isoformat()
        value = _number(row["value"])
        flow = _number(row.get("flow", 0))
        if value < 0 or (series and day <= series[-1]["date"]):
            raise ValueError("市值须非负，日期须严格递增")
        if not series and not flow:
            flow = value
        if previous:
            factor = (value - flow) / previous
        elif flow > 0:
            factor = value / flow
        elif not value and not flow:
            factor = 1
        else:
            raise ValueError("期初资金不足，无法计算收益率")
        if factor < 0 or not isfinite(nav * factor * 100):
            raise ValueError("请检查净流入、交易日期和账户估值")
        nav *= factor
        investor.append({"date": day, "amount": -flow})
        series.append(
            {"date": day, "value": value, "flow": flow, "nav": nav, "return_pct": 100 * (factor - 1)}
        )
        previous = value
    invested = -fsum(r["amount"] for r in investor)
    investor.append({"date": day, "amount": value})
    return dict(
        series=series,
        twr=100 * (nav - 1),
        net_investment=invested,
        profit=value - invested,
        **calculate_xirr(investor),
    )
