"""TradingView public scanner. Timestamps are bar starts, not tick times."""

from datetime import UTC, datetime

from curl_cffi import requests

from fundforge.data.cleaning.series import number

SYMBOLS = {
    "IBEX": "TVC:IBEX35",
    "SMI": "SIX:SMI",
    "SSE": "SSE:000001",
    "SZ": "SZSE:399001",
    "CYB": "SZSE:399006",
    "CSI300": "SSE:000300",
    "STAR50": "SSE:000688",
    "HSI": "HSI:HSI",
    "HSTECH": "HSI:HSTECH",
    "A50": "FTSE:XIN9",
    "N225": "TVC:NI225",
    "KOSPI": "KRX:KOSPI",
    "TWII": "TWSE:IX0001",
    "NIFTY": "NSE:NIFTY",
    "SPX": "SP:SPX",
    "IXIC": "NASDAQ:IXIC",
    "DJI": "TVC:DJI",
    "RUT": "TVC:RUT",
    "SOX": "NASDAQ:SOX",
    "NDX": "NASDAQ:NDX",
    "DAX": "XETR:DAX",
    "FTSE": "TVC:UKX",
    "CAC": "TVC:CAC40",
    "SX5E": "TVC:SX5E",
    "VIX": "TVC:VIX",
    "US10Y": "TVC:US10Y",
    "DXY": "TVC:DXY",
    "CNH": "FX:USDCNH",
    "XAU": "TVC:GOLD",
    "WTI": "NYMEX:CL1!",
    "BTC": "BITSTAMP:BTCUSD",
    "ETH": "BITSTAMP:ETHUSD",
    "BRENT": "ICEEUR:BRN1!",
    "JPY": "FX:USDJPY",
    "EUR": "FX:EURUSD",
    "XAG": "TVC:SILVER",
}
SECTORS = {
    "Finance": "金融",
    "Electronic Technology": "电子科技",
    "Technology Services": "信息技术",
    "Health Technology": "医药",
    "Health Services": "医疗服务",
    "Retail Trade": "零售",
    "Energy Minerals": "能源",
    "Consumer Non-Durables": "日常消费",
    "Consumer Durables": "耐用品",
    "Consumer Services": "消费服务",
    "Commercial Services": "商业服务",
    "Utilities": "公用事业",
    "Producer Manufacturing": "装备制造",
    "Industrial Services": "工业服务",
    "Process Industries": "加工制造",
    "Non-Energy Minerals": "金属矿业",
    "Transportation": "运输",
    "Communications": "通信",
    "Distribution Services": "分销",
    "Miscellaneous": "其他",
}


def _scan(market, **query):
    response = requests.post(
        f"https://scanner.tradingview.com/{market}/scan", json=query, impersonate="chrome", timeout=7
    )
    response.raise_for_status()
    return response.json()["data"]


def snapshots():
    keys = {ticker: key for key, ticker in SYMBOLS.items()}
    columns = ["close", "change", "change_abs", "time|5", "time", "open"]
    # FTSE supplies no Yahoo intraday bars. Sample actual intraday candle opens.
    for period in (240, 120, 60, 30, 15, 5):
        columns.extend([f"time|{period}", f"open|{period}", f"time[1]|{period}", f"open[1]|{period}"])
    result = {}
    for row in _scan("global", columns=columns, symbols={"tickers": list(keys)}):
        key = keys.get(row["s"])
        price, pct, change, stamp, *bars = map(number, row["d"])
        if not key or not price or price <= 0 or change is None or pct is None:
            continue
        daily = bars[0] if bars else None
        as_of = datetime.fromtimestamp(stamp or daily, UTC).isoformat() if stamp or daily else None
        points = {}
        if stamp:
            # All supported cash index sessions open and close on the same UTC date.
            day = datetime.fromtimestamp(stamp, UTC).date()
            for ts, value in zip(bars[::2], bars[1::2]):
                if (
                    ts
                    and ts <= stamp
                    and value
                    and value > 0
                    and datetime.fromtimestamp(ts, UTC).date() == day
                ):
                    points[ts] = value
            points[stamp] = price
        result[key] = {
            "price": price,
            "pct": pct,
            "change": change,
            "as_of": as_of,
            "interval": "5m" if stamp else "1d",
            "source": "TradingView",
            "points": [[int(ts), points[ts]] for ts in sorted(points)],
        }
    return result


def members(market):
    query = {
        "columns": [
            "name",
            "sector",
            "total_shares_outstanding",
            "close",
            "change",
            "currency",
            "type",
            "description",
        ],
        "options": {"lang": "zh"},
        "sort": {"sortBy": "market_cap_basic", "sortOrder": "desc"},
        "range": [0, 7000],
    }
    if market == "cn":
        query["columns"].append("industry.tr")
    if market == "sp500":
        query["symbols"] = {"groups": [{"type": "index", "values": ["SP:SPX"]}]}
    elif market == "adr":
        query["filter"] = [{"left": "country", "operation": "equal", "right": "China"}]
    else:
        query["filter"] = [{"left": "type", "operation": "equal", "right": "stock"}]
    rows = []
    for item in _scan("china" if market == "cn" else "america", **query):
        code, sector, shares, close, pct, currency, kind, *labels = item["d"]
        name = str(labels[0] or "").strip() if labels else ""
        if kind not in {"stock", "dr"} or not code:
            continue
        if market == "adr" and item["s"].split(":")[0] not in {"NASDAQ", "NYSE", "AMEX"}:
            continue
        # Company capitalization repeats for multiple share classes (e.g. GOOG and GOOGL).
        shares, close, pct = number(shares), number(close), number(pct)
        if not shares or shares <= 0 or not close or close <= 0:
            continue
        cap = shares * close
        if market == "cn" and not code.startswith(("0", "3", "6", "920", "4", "8")):
            continue
        if not sector or not number(cap) or pct is None or pct <= -100:
            continue
        if currency != ("CNY" if market == "cn" else "USD"):
            continue
        rows.append(
            {
                "code": code,
                "name": name if name != code else "",
                "sector": SECTORS.get(sector, sector),
                "industry": labels[1] if len(labels) > 1 and labels[1] else "未分类",
                "cap": cap,
                "price": close,
                "pct": pct,
            }
        )
    return rows
