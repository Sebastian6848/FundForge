"""Yahoo Finance equity adapters. yfinance is loaded only when selected."""

from fundforge.data.cleaning.equity import BALANCE, CASH, INCOME, dividend, local_time, mapped, statement
from fundforge.data.cleaning.series import is_mainland
from fundforge.data.providers.yahoo.prices import yahoo_symbol

NAMES = {
    INCOME: "Total Revenue|Cost Of Revenue|Gross Profit|Operating Income|Pretax Income|Tax Provision|Net Income|Basic EPS|Diluted EPS|EBITDA|Research And Development",
    BALANCE: "Total Assets|Total Liabilities Net Minority Interest|Stockholders Equity|Current Assets|Current Liabilities|Cash And Cash Equivalents|Inventory|Accounts Receivable|Long Term Debt|Total Debt",
    CASH: "Operating Cash Flow|Investing Cash Flow|Financing Cash Flow|Capital Expenditure|Free Cash Flow|Cash Dividends Paid|Changes In Cash",
}


def ticker(code):
    import yfinance as yf

    return yf.Ticker(yahoo_symbol(code))


def info(code, stock=None):
    data = (stock if stock is not None else ticker(code)).info
    if str(data.get("symbol", "")).upper() != yahoo_symbol(code):
        raise ValueError("Unexpected Yahoo instrument")
    return data


def profile(code):
    r = info(code)
    return {
        "name": r.get("longName") or r.get("shortName"),
        "exchange": r.get("fullExchangeName"),
        "currency": r.get("currency"),
        "country": r.get("country"),
        "industry": r.get("industry"),
        "sector": r.get("sector"),
        "website": r.get("website"),
        "description": r.get("longBusinessSummary"),
        "employees": r.get("fullTimeEmployees"),
        "financial_currency": r.get("financialCurrency"),
    }


def valuation(code):
    r = info(code)
    return {
        "currency": r.get("currency"),
        "market_cap": r.get("marketCap"),
        "pe_ttm": r.get("trailingPE"),
        "forward_pe": r.get("forwardPE"),
        "pb": r.get("priceToBook"),
        "ps_ttm": r.get("priceToSalesTrailing12Months"),
        "dividend_yield_pct": r.get("dividendYield"),
        "enterprise_value": r.get("enterpriseValue")
        if r.get("currency") == r.get("financialCurrency")
        else None,
        "financial_currency": r.get("financialCurrency"),
        "ev_ebitda": r.get("enterpriseToEbitda"),
        "as_of": local_time(r.get("regularMarketTime"), r.get("exchangeTimezoneName") or "UTC"),
    }


def quote(code):
    r = info(code)
    return {
        "code": code[2:] if is_mainland(code) else code,
        "name": r.get("shortName"),
        "exchange": r.get("exchange"),
        "currency": r.get("currency"),
        "price": r.get("regularMarketPrice"),
        "prevClose": r.get("regularMarketPreviousClose"),
        "open": r.get("regularMarketOpen"),
        "high": r.get("regularMarketDayHigh"),
        "low": r.get("regularMarketDayLow"),
        "volume": r.get("regularMarketVolume"),
        "marketCap": r.get("marketCap"),
        "pe": r.get("trailingPE"),
        "as_of": local_time(r.get("regularMarketTime"), r.get("exchangeTimezoneName") or "UTC"),
        "kind": "delayed" if r.get("exchangeDataDelayedBy") else "quote",
    }


def financials(code, period, sections):
    stock = ticker(code)
    data = info(code, stock)
    currency = data.get("financialCurrency")
    prefix = "quarterly_" if period == "quarterly" else ""
    rows = []
    for section in sections:
        attr = {INCOME: "income_stmt", BALANCE: "balance_sheet", CASH: "cashflow"}[section]
        frame = getattr(stock, prefix + attr)
        for stamp, column in frame.items():
            rows.append(statement(section, stamp, currency, mapped(section, column, NAMES[section])))
    return rows


def dividends(code):
    stock = ticker(code)
    events = stock.dividends
    currency = stock.history_metadata.get("currency")
    return [dividend(stamp, value, currency) for stamp, value in events.items()]
