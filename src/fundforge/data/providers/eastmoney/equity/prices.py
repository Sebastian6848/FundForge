import requests

from fundforge.data.cleaning.equity import hk_currency
from fundforge.data.cleaning.series import number
from fundforge.data.providers.eastmoney.market_data import market


def eastmoney_quote(code):
    from fundforge.data.cleaning.equity import local_time

    from .symbols import to_eastmoney_secid

    hk = code.endswith(".HK")
    digits = code[:-3].zfill(5) if hk else code[2:]
    secid = "116." + digits if hk else to_eastmoney_secid(digits)
    r = requests.get(
        "https://push2.eastmoney.com/api/qt/stock/get",
        params={
            "secid": secid,
            "fields": "f43,f44,f45,f46,f47,f48,f57,f58,f60,f116,f162,f167,f86,f170,f191",
            "fltt": 2,
        },
        headers={"Referer": "https://quote.eastmoney.com/"},
        timeout=(2, 6),
    )
    r.raise_for_status()
    row = r.json()["data"]
    if row["f57"] != digits:
        return None
    volume = number(row.get("f47"))
    return {
        "code": code if hk else digits,
        "name": row.get("f58"),
        "currency": hk_currency(code) if hk else "CNY",
        "exchange": "hk" if hk else code[:2],
        "price": row["f43"],
        "prevClose": row.get("f60"),
        "open": row.get("f46"),
        "high": row.get("f44"),
        "low": row.get("f45"),
        "volume": volume if hk or volume is None else volume * 100,
        "amount": row.get("f48"),
        "marketCap": row.get("f116"),
        "pb": row.get("f167"),
        "pe": number(row.get("f162")) or None,
        "as_of": local_time(row.get("f86"), "Asia/Hong_Kong" if hk else "Asia/Shanghai"),
        "kind": "delayed" if hk else "quote",
    }


def eastmoney_hk_bars(code, period, adjust, start, end):
    return market.get_a_stock_kline(
        "116." + code[:-3].zfill(5),
        klt=period,
        fqt=adjust,
        start_date=start.replace("-", "") or "19900101",
        end_date=end.replace("-", "") or "20500101",
    )


def mainland_bars(code, period, adjust, start, end):
    begin = start.replace("-", "") or "19900101"
    finish = end.replace("-", "") or "20500101"
    rows = market.get_a_stock_kline(code[2:], klt=period, fqt=adjust, start_date=begin, end_date=finish)
    for row in rows:
        volume = number(row.get("volume"))
        yield dict(row, volume=volume * 100 if volume is not None else None)
