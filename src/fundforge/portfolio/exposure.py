"""Mark positions and aggregate one level of reported equity exposure."""

import logging
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal

from fundforge.analytics.risk.relative import concentration
from fundforge.data.cleaning.funds import percent
from fundforge.data.cleaning.series import number, quote_time
from fundforge.infrastructure.database.models import AssetLedger
from fundforge.portfolio.ledgers import describe, fail

logger = logging.getLogger(__name__)


def mark(row, data, session):
    if row["kind"] == "cash":
        return 1, "余额", ""
    try:
        if row["kind"] == "stock":
            quote = data.quote(row["code"])
            if quote["success"]:
                item = quote["data"]
                pct = number(item.get("changePercent"))
                prev = number(item.get("prevClose"))
                if pct is None and (prev or 0) > 0:
                    pct = (item["price"] / prev - 1) * 100
                row["change_pct"] = pct
                return item["price"], quote["source"], item.get("as_of")
        else:
            item = data.fund_estimate(row["code"]) or {}
            estimate = number(item.get("estimate_value"))
            nav = number(item.get("net_worth"))
            stamp = quote_time(item.get("estimate_time")) or ""
            day = quote_time(item.get("net_worth_date")) or ""
            estimated_pct = percent(item.get("estimate_change"))
            published_pct = percent(item.get("nav_change"))
            can_derive = estimated_pct is not None and (nav or 0) > 0 and estimated_pct > -100
            if (
                stamp[:10] == session
                and (stamp[:10] > day[:10] or not nav)
                and ((estimate or 0) > 0 or can_derive)
            ):
                if (estimate or 0) <= 0:
                    estimate = nav * (1 + estimated_pct / 100)
                if estimated_pct is None and (nav or 0) > 0 and day:
                    estimated_pct = (estimate / nav - 1) * 100
                row.update(change_pct=estimated_pct, estimated=True)
                source = "新浪估算" if item.get("estimate_source") == "sina" else "天天基金估算"
                return estimate, source, stamp
            if (nav or 0) > 0:
                if day[:10] != session:
                    row["change_pct"] = None
                elif published_pct is None and stamp and stamp[:10] == day[:10]:
                    row.update(change_pct=estimated_pct, estimated=estimated_pct is not None)
                else:
                    row["change_pct"] = published_pct
                return nav, "新浪净值" if item.get("nav_source") == "sina" else "天天基金净值", day
    except Exception:
        logger.debug("Position quote unavailable", exc_info=True)
    return row["cost"], "成本代替", ""


def money(units, price):
    return Decimal(str(units)) * Decimal(str(price))


def analyze(sdk, ledger_id, penetrate=False):
    with sdk.sessions() as db:
        book = db.get(AssetLedger, ledger_id)
        if book is None:
            fail("找不到该账本", 404)
        result = describe(book)

    session = sdk.data.fund_session() if any(p["kind"] == "fund" for p in result["positions"]) else None

    def fetch(row):
        price, source, stamp = mark(row, sdk.data, session)
        value = money(row["units"], price)
        cost = money(row["units"], row["cost"])
        row.update(price=price, source=source, stamp=stamp, value=float(value), profit=float(value - cost))
        stocks = []
        if row["kind"] == "stock":
            stocks = [{"code": row["code"], "name": row["name"], "ratio": 100}]
        if row["kind"] == "fund" and penetrate:
            try:
                report = sdk.holdings(row["code"])
                if report.get("success") and report.get("report_date"):
                    stocks = report.get("stock_codes") or []
                    row.update(report_date=report["report_date"], report_source=report.get("source"))
            except Exception:
                logger.debug("Fund disclosure unavailable", exc_info=True)
        return value, cost, stocks

    exposure = {}
    total = invested = Decimal(0)
    with ThreadPoolExecutor(max_workers=5) as pool:
        for row, (value, cost, stocks) in zip(result["positions"], pool.map(fetch, result["positions"])):
            total += value
            invested += cost
            seen = set()
            for stock in stocks:
                ratio = number(stock.get("ratio"))
                code = stock.get("code")
                if not code or code in seen or not ratio or not 0 < ratio <= 100:
                    continue
                seen.add(code)
                entry = exposure.setdefault(
                    code, {"code": code, "name": stock.get("name") or code, "value": Decimal(0), "parts": []}
                )
                part = money(value, ratio) / 100
                entry["value"] += part
                entry["parts"].append(
                    {
                        "name": row["name"],
                        "code": row["code"],
                        "kind": row["kind"],
                        "ratio": ratio,
                        "value": float(part),
                        "date": row.get("report_date"),
                    }
                )
            if penetrate and row["kind"] == "fund":
                row["reported"] = len(seen)
    for item in exposure.values():
        item["value"] = float(item["value"])
    fallback = [row for row in result["positions"] if row["source"] == "成本代替"]
    return dict(
        result,
        valuation_quality={
            "cost_fallback_count": len(fallback),
            "cost_fallback_value": sum(row["value"] for row in fallback),
        },
        concentration=concentration([row["value"] / float(total) for row in result["positions"]])
        if total and not fallback
        else None,
        reported_equity_pct=sum(item["value"] for item in exposure.values()) / float(total) * 100
        if penetrate and total and not fallback
        else None,
        total=float(total),
        profit=float(total - invested),
        exposure=sorted(exposure.values(), key=lambda item: -item["value"]),
    )
