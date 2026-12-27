from datetime import datetime
from zoneinfo import ZoneInfo

from curl_cffi import requests

from fundforge.data.cleaning.series import number

SYMBOLS = {
    "IBEX": "^IBEX",
    "SMI": "^SSMI",
    "SSE": "000001.SS",
    "SZ": "399001.SZ",
    "CYB": "399006.SZ",
    "CSI300": "000300.SS",
    "STAR50": "000688.SS",
    "HSI": "^HSI",
    "HSTECH": "HSTECH.HK",
    "A50": "XIN9.FGI",
    "N225": "^N225",
    "KOSPI": "^KS11",
    "TWII": "^TWII",
    "NIFTY": "^NSEI",
    "SPX": "^GSPC",
    "IXIC": "^IXIC",
    "DJI": "^DJI",
    "RUT": "^RUT",
    "SOX": "^SOX",
    "NDX": "^NDX",
    "DAX": "^GDAXI",
    "FTSE": "^FTSE",
    "CAC": "^FCHI",
    "SX5E": "^STOXX50E",
    "VIX": "^VIX",
    "US10Y": "^TNX",
    "DXY": "DX-Y.NYB",
    "CNH": "CNH=X",
    "WTI": "CL=F",
    "BTC": "BTC-USD",
    "ETH": "ETH-USD",
    "BRENT": "BZ=F",
    "JPY": "JPY=X",
    "EUR": "EURUSD=X",
}


def intraday(key):
    symbol = SYMBOLS.get(key)
    if not symbol:
        return None
    response = requests.get(
        f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}",
        params={"interval": "5m", "range": "1d"},
        impersonate="chrome",
        timeout=4,
    )
    response.raise_for_status()
    return parse_chart(response.json()["chart"]["result"][0], symbol)


def parse_chart(chart, symbol):
    meta = chart["meta"]
    price, prev = number(meta.get("regularMarketPrice")), number(meta.get("previousClose"))
    if meta["symbol"] != symbol or not price or price <= 0 or not prev or prev <= 0:
        return None
    zone = ZoneInfo(meta["exchangeTimezoneName"])
    stamp = meta["regularMarketTime"]
    as_of = datetime.fromtimestamp(stamp, zone)
    points = {}
    for ts, close in zip(chart.get("timestamp") or [], chart["indicators"]["quote"][0].get("close") or []):
        value = number(close)
        if value and value > 0 and ts <= stamp and datetime.fromtimestamp(ts, zone).date() == as_of.date():
            points[ts] = value
    if points:
        points[stamp] = price
    return {
        "price": price,
        "change": price - prev,
        "pct": (price / prev - 1) * 100,
        "source": "Yahoo Finance",
        "as_of": as_of.isoformat(),
        "points": [[t, points[t]] for t in sorted(points)],
    }


FUTURES = {
    "GOLD": "GC=F",
    "SILVER": "SI=F",
    "COPPER": "HG=F",
    "PLATINUM": "PL=F",
    "PALLADIUM": "PA=F",
    "GAS": "NG=F",
    "CORN": "ZC=F",
    "SOY": "ZS=F",
    "WHEAT": "ZW=F",
    "COFFEE": "KC=F",
}


def daily(key, field):
    symbol = FUTURES.get(key) or SYMBOLS[key]
    response = requests.get(
        f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}",
        params={"interval": "1d", "range": "1y"},
        impersonate="chrome",
        timeout=6,
    )
    response.raise_for_status()
    return parse_daily(response.json()["chart"]["result"][0], symbol, field)


def parse_daily(chart, symbol, field):
    meta = chart["meta"]
    if meta["symbol"] != symbol:
        return []
    zone = ZoneInfo(meta["exchangeTimezoneName"])
    points = {}
    values = chart["indicators"]["quote"][0].get(field) or []
    for ts, raw in zip(chart.get("timestamp") or [], values):
        value = number(raw)
        if value and value > 0 and ts <= meta["regularMarketTime"]:
            date = datetime.fromtimestamp(ts, zone).date().isoformat()
            points[date] = round(value, 5)
    return [[date, points[date]] for date in sorted(points)]
