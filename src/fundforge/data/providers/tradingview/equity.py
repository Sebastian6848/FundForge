import requests

from fundforge.data.cleaning.equity import local_time
from fundforge.data.cleaning.listings import listing
from fundforge.data.cleaning.series import is_mainland, number

EXCHANGES = {
    "SS": ("SSE", "Asia/Shanghai"),
    "SZ": ("SZSE", "Asia/Shanghai"),
    "HK": ("HKEX", "Asia/Hong_Kong"),
    "T": ("TSE", "Asia/Tokyo"),
    "DE": ("XETR", "Europe/Berlin"),
    "L": ("LSE", "Europe/London"),
    "PA": ("EURONEXT", "Europe/Paris"),
    "AS": ("EURONEXT", "Europe/Amsterdam"),
    "TO": ("TSX", "America/Toronto"),
    "AX": ("ASX", "Australia/Sydney"),
    "NS": ("NSE", "Asia/Kolkata"),
    "TW": ("TWSE", "Asia/Taipei"),
    "KS": ("KRX", "Asia/Seoul"),
    "SW": ("SIX", "Europe/Zurich"),
    "MI": ("MIL", "Europe/Rome"),
    "MC": ("BME", "Europe/Madrid"),
    "SI": ("SGX", "Asia/Singapore"),
    "SA": ("BMFBOVESPA", "America/Sao_Paulo"),
}


def supports(code):
    return listing(code)[1] in EXCHANGES and not code.startswith("^")


def get(url, **params):
    response = requests.get(url, params=params, timeout=(3, 7))
    response.raise_for_status()
    return response


def tradingview(code):
    name, suffix = listing(code)
    exchange, zone = EXCHANGES[suffix]
    if suffix == "HK":
        name = str(int(name))
    fields = (
        "name,description,exchange,currency,close,open,high,low,volume,change,change_abs,"
        "price_earnings_ttm,price_book_ratio,price_sales_ratio,dividends_yield_current,"
        "sector,industry,country,update_mode,last_bar_update_time"
    )
    r = get("https://scanner.tradingview.com/symbol", symbol=exchange + ":" + name, fields=fields).json()
    if r.get("name") != name or r.get("exchange") != exchange:
        raise ValueError("TradingView listing mismatch")
    return r, local_time(r.get("last_bar_update_time"), zone)


def quote(code):
    r, stamp = tradingview(code)
    close, change = number(r.get("close")), number(r.get("change_abs"))
    return {
        "code": code[2:] if is_mainland(code) else code,
        "name": r.get("description"),
        "price": close,
        "prevClose": round(close - change, 8) if close and change is not None else None,
        "open": r.get("open"),
        "high": r.get("high"),
        "low": r.get("low"),
        "volume": r.get("volume"),
        "currency": r.get("currency"),
        "exchange": r["exchange"],
        "as_of": stamp,
        "kind": "delayed" if "delayed" in (r.get("update_mode") or "") else "quote",
        "pe": r.get("price_earnings_ttm"),
    }


def valuation(code):
    r, stamp = tradingview(code)
    # market_cap_basic may be converted to USD. Never label it with the quote currency.
    return {
        "currency": r.get("currency"),
        "as_of": stamp,
        "pe_ttm": r.get("price_earnings_ttm"),
        "pb": r.get("price_book_ratio"),
        "ps_ttm": r.get("price_sales_ratio"),
        "dividend_yield_pct": r.get("dividends_yield_current"),
    }


def profile(code):
    r, _ = tradingview(code)
    return {
        "name": r.get("description"),
        "currency": r.get("currency"),
        "exchange": r["exchange"],
        "industry": r.get("industry"),
        "sector": r.get("sector"),
        "country": r.get("country"),
    }
