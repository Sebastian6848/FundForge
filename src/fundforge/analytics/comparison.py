"""Common fund risk statistics and dated disclosure fields."""

from math import isfinite

from fundforge.analytics.risk.core import performance, rounded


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
