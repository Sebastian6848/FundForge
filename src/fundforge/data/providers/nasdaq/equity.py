"""US stocks via Nasdaq public tables. Financial statements are displayed in thousands of USD."""

from datetime import datetime

import requests

from fundforge.data.cleaning.equity import BALANCE, CASH, INCOME, dividend, mapped, statement

NAMES = {
    INCOME: "Total Revenue|Cost of Revenue|Gross Profit|Operating Income|Earnings Before Tax|Income Tax|Net Income||||Research and Development",
    BALANCE: "Total Assets|Total Liabilities|Total Equity|Total Current Assets|Total Current Liabilities|Cash and Cash Equivalents|Inventory|Net Receivables|Long-Term Debt|",
    CASH: "Net Cash Flow-Operating|Net Cash Flows-Investing|Net Cash Flows-Financing|Capital Expenditures|||Net Cash Flow",
}


def fetch(code, endpoint):
    response = requests.get(
        "https://api.nasdaq.com/api/" + endpoint,
        headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"},
        timeout=(3, 7),
    )
    response.raise_for_status()
    data = response.json()["data"]
    if not data or isinstance(data.get("symbol"), str) and data["symbol"] != code:
        raise ValueError("Unexpected Nasdaq instrument")
    return data


def us_date(value):
    try:
        return datetime.strptime(value, "%m/%d/%Y").date().isoformat()
    except (TypeError, ValueError):
        return None


def value(raw):
    return str(raw).replace("$", "").replace(",", "").replace("%", "").strip()


def profile(code):
    r = {
        k: v.get("value")
        for k, v in fetch(code, f"company/{code}/company-profile").items()
        if isinstance(v, dict)
    }
    if r.get("Symbol") != code:
        return None
    return {
        "name": r.get("CompanyName"),
        "sector": r.get("Sector"),
        "industry": r.get("Industry"),
        "description": r.get("CompanyDescription"),
        "website": r.get("CompanyUrl"),
        "currency": "USD",
    }


def dividends(code):
    data = fetch(code, f"quote/{code}/dividends?assetclass=stocks")
    return [
        dividend(
            us_date(r.get("exOrEffDate")),
            value(r.get("amount")),
            r.get("currency") or "USD",
            us_date(r.get("paymentDate")),
            us_date(r.get("recordDate")),
            us_date(r.get("declarationDate")),
        )
        for r in data["dividends"]["rows"]
        if r.get("type") in ("Cash", "Special", "Special Cash")
    ]


def valuation(code):
    r = fetch(code, f"quote/{code}/summary?assetclass=stocks")["summaryData"]
    return {
        "currency": "USD",
        "market_cap": value(r.get("MarketCap", {}).get("value")),
        "dividend_yield_pct": value(r.get("Yield", {}).get("value")),
    }


def financials(code, period, sections):
    data = fetch(code, f"company/{code}/financials?frequency={1 if period == 'annual' else 2}")
    result = []
    for section in sections:
        table = data[
            {INCOME: "incomeStatementTable", BALANCE: "balanceSheetTable", CASH: "cashFlowTable"}[section]
        ]
        for column, label in table["headers"].items():
            stamp = us_date(label)
            if not stamp:
                continue
            raw = {r["value1"]: value(r.get(column)) for r in table["rows"]}
            fields = mapped(section, raw, NAMES[section])
            result.append(
                statement(section, stamp, "USD", {k: v * 1000 for k, v in fields.items() if v is not None})
            )
    return result


def quote(code):
    data = fetch(code, f"quote/{code}/info?assetclass=stocks")
    if data.get("symbol") != code:
        return None
    row = data["primaryData"]
    stamp = str(row.get("lastTradeTimestamp", "")).removesuffix(" ET")
    as_of = None
    for fmt in ("%b %d, %Y %I:%M %p", "%b %d, %Y"):
        try:
            parsed = datetime.strptime(stamp, fmt)
            as_of = parsed.isoformat() if "%I" in fmt else parsed.date().isoformat()
            break
        except ValueError:
            continue
    return {
        "code": code,
        "name": data["companyName"],
        "exchange": data["exchange"],
        "currency": row.get("currency") or "USD",
        "price": value(row.get("lastSalePrice")),
        "volume": value(row.get("volume")),
        "change": value(row.get("netChange")),
        "changePercent": value(row.get("percentageChange")),
        "as_of": as_of,
        "kind": "quote" if row.get("isRealTime") is True else "delayed",
    }
