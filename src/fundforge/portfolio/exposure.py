"""Mark positions and aggregate one level of reported equity exposure."""

import logging
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal

from fundforge.data.cleaning.series import number, quote_time
from fundforge.infrastructure.database.models import AssetLedger
from fundforge.portfolio.ledgers import describe, fail

logger = logging.getLogger(__name__)


def mark(row, data):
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
            if (estimate or 0) > 0 and stamp and (stamp[:10] > day or not nav):
                return estimate, "天天基金估算", stamp
            if (nav or 0) > 0:
                return nav, "天天基金净值", day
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

    def fetch(row):
        price, source, stamp = mark(row, sdk.data)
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
    return dict(
        result,
        total=float(total),
        profit=float(total - invested),
        exposure=sorted(exposure.values(), key=lambda item: -item["value"]),
    )
