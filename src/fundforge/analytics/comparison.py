"""Compare only like funds over observations available to every series."""

import re
from datetime import date
from itertools import combinations
from math import isfinite

from fundforge.analytics.risk.core import levels, months_before, performance, rounded, underwater
from fundforge.core.errors import ServiceError

GROUPS = (
    ("qdii", "QDII", "QDII|海外型"),
    ("fof", "FOF", "FOF|基金中基金"),
    ("zs", "指数型", "指数|ETF"),
    ("zq", "债券型", "^债券|纯债|^固收"),
    ("hh", "混合型", "混合"),
    ("gp", "股票型", "股票"),
)
MONTHS = {"1m": 1, "3m": 3, "6m": 6, "1y": 12, "3y": 36}


def peer_group(labels):
    group = None
    for label in labels:
        label = (label or "").strip()
        match = next(
            ((key, name) for key, name, pattern in GROUPS if re.search(pattern, label, re.IGNORECASE)), None
        )
        if not match or "货币" in label:
            raise ServiceError({"error": "无法确认可比基金类型，请选择分类明确的非货币基金"}, 400)
        key, name = match
        if key in ("zs", "qdii"):
            # An index or overseas mandate can still hold a different asset class.
            name = label.replace("－", "-").strip()
        if group and group != (key, name):
            raise ServiceError({"error": f"已选{group[1]}，无法加入{name}。请清空后切换类型。"}, 400)
        group = key, name
    return group


def period_start(end, period):
    if period not in MONTHS:
        raise ServiceError({"error": "不支持的对比区间"}, 400)
    return months_before(end, MONTHS[period])


def compare_series(histories, period):
    values = {code: levels(rows) for code, rows in histories.items()}
    common = sorted(set.intersection(*(set(points) for points in values.values())))
    if common:
        start = period_start(date.fromisoformat(common[-1]), period).isoformat()
        common = [day for day in common if day >= start]
    if len(common) < 2:
        raise ServiceError({"error": "共同净值日期不足两个，请换一组基金或延长区间"}, 422)

    series = []
    for code, points in values.items():
        samples = [points[d] for d in common]
        gains = [round((v / samples[0] - 1) * 100, 4) for v in samples]
        drawdowns = [round(d * 100, 4) for d in underwater(samples)]
        series.append(
            dict(
                code=code,
                gains=gains,
                drawdowns=drawdowns,
                gain=gains[-1],
                drawdown=min(drawdowns),
                underwater=drawdowns[-1],
                **interval_risk(samples),
            )
        )
    return {"dates": common, "series": series, "basis": "unit"}


def interval_risk(values):
    if len(values) < 11:
        return {"volatility": None, "downside": None, "sharpe": None}
    stats = performance(values)
    return {
        "volatility": rounded(stats["volatility"]),
        "downside": rounded(stats["downside_deviation"]),
        "sharpe": rounded(stats["sharpe_ratio"]),
    }


def _number(value):
    return isinstance(value, (int, float)) and isfinite(value) and value >= 0


def disclosure(code, detail):
    pf = detail.get("portfolio") or {}
    date_label = pf.get("report_date")
    assets = {
        r["date"]: r["net_assets_100m_cny"]
        for r in pf.get("allocation_history") or []
        if r.get("date") and _number(r.get("net_assets_100m_cny"))
    }
    current = (pf.get("allocation") or {}).get("net_assets_100m_cny")
    if date_label and _number(current):
        assets[date_label] = current
    fees = {k: v for k, v in (detail.get("fees_pct") or {}).items() if _number(v)}
    industries = {
        r["name"]: r["ratio"]
        for r in pf.get("industry_weights") or []
        if r.get("name") and _number(r.get("ratio"))
    }
    stocks = {}
    complete = True
    for row in pf.get("stock_codes") or []:
        if (
            not isinstance(row, dict)
            or not row.get("code")
            or not _number(row.get("ratio"))
            or row.get("ratio_available") is False
        ):
            complete = False
            continue
        symbol = row["code"]
        if symbol not in stocks:
            stocks[symbol] = {"code": symbol, "name": row.get("name") or symbol, "weight": row["ratio"]}
    top = sorted(stocks.values(), key=lambda r: -r["weight"])[:10]
    return {
        "code": code,
        "date": date_label,
        "assets": dict(sorted(assets.items())[-8:]),
        "fees": fees,
        "industries": industries,
        "stocks": top,
        "complete": complete,
        "missing": not detail,
    }


def _overlap(left, right):
    pair = {"codes": [left["code"], right["code"]], "weight": None, "shared": []}
    if not left["date"] or not right["date"] or not all(f["stocks"] and f["complete"] for f in (left, right)):
        return dict(pair, reason="缺少报告期或重仓股权重")
    if left["date"] != right["date"]:
        return dict(pair, reason="报告期不一致")
    other = {s["code"]: s for s in right["stocks"]}
    common = []
    for stock in left["stocks"]:
        match = other.get(stock["code"])
        if match:
            a, b = stock["weight"], match["weight"]
            common.append(
                {"code": stock["code"], "name": stock["name"], "left": a, "right": b, "weight": min(a, b)}
            )
    return dict(
        pair,
        date=left["date"],
        weight=round(sum(s["weight"] for s in common), 4),
        shared=sorted(common, key=lambda s: -s["weight"]),
    )


def compare_disclosures(profiles):
    return {"profiles": profiles, "pairs": [_overlap(a, b) for a, b in combinations(profiles, 2)]}
