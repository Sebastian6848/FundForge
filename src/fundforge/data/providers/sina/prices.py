import requests

from fundforge.data.cleaning.equity import hk_currency
from fundforge.data.providers.akshare.runtime import run_js_provider


def sina_quote(code):
    response = requests.get(
        "https://hq.sinajs.cn/list=" + code, headers={"Referer": "https://finance.sina.com.cn/"}, timeout=5
    )
    response.raise_for_status()
    text = response.content.decode("gb18030")
    if f"hq_str_{code}=" not in text:
        return None
    parts = text.split('"')[1].split(",")
    return {
        "code": code[2:],
        "name": parts[0],
        "open": parts[1],
        "prevClose": parts[2],
        "price": parts[3],
        "high": parts[4],
        "low": parts[5],
        "volume": parts[8],
        "amount": parts[9],
        "as_of": " ".join(parts[30:32]),
    }


def sina_bars(code, period, adjust):
    import akshare as ak

    hk = code.endswith(".HK")
    fetch = ak.stock_hk_hist_sina if hk else ak.stock_zh_a_hist_sina
    frame = run_js_provider(
        fetch,
        symbol=code[:-3].zfill(5) if hk else code,
        period=period,
        adjust="" if adjust == "none" else adjust,
    )
    return frame.to_dict("records")


def overseas_sina_quote(code):
    hk = code.endswith(".HK")
    key = "rt_hk" + code[:-3].zfill(5) if hk else "gb_" + code.lower()
    response = requests.get(
        "https://hq.sinajs.cn/list=" + key,
        headers={"Referer": "https://finance.sina.com.cn/"},
        timeout=(2, 5),
    )
    response.raise_for_status()
    line = response.content.decode("gb18030")
    if f'hq_str_{key}="' not in line:
        return None
    fields = line.split('"')[1].split(",")
    if hk:
        return {
            "code": code,
            "currency": hk_currency(code),
            "exchange": "hk",
            "name": fields[1],
            "open": fields[2],
            "prevClose": fields[3],
            "high": fields[4],
            "low": fields[5],
            "price": fields[6],
            "volume": fields[12],
            "amount": fields[11],
            "pe": fields[13],
            "as_of": " ".join(fields[17:19]),
            "kind": "delayed",
        }
    return {
        "code": code,
        "currency": "USD",
        "exchange": "us",
        "name": fields[0],
        "price": fields[1],
        "open": fields[5],
        "high": fields[6],
        "low": fields[7],
        "volume": fields[10],
        "marketCap": fields[12],
        "pe": fields[14],
        "prevClose": fields[26],
        "as_of": fields[3] + "+08:00",
        "kind": "delayed",
    }
