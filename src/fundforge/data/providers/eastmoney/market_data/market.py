"""东方财富板块成份股与 A 股历史 K 线。"""

import logging
from typing import Any, Dict, List
from urllib.parse import urlencode

from ..equity.symbols import to_eastmoney_secid
from .request import get_json

logger = logging.getLogger(__name__)


EM_UT = "bd1d9ddb04089700cf9c27f6f7426281"
EM_REFERER = "https://quote.eastmoney.com/"

KLINE_UT = "7eea3edcaed734bea9cbfc24409ed989"


def get_industry_constituents(
    board_code: str,
    *,
    page: int = 1,
    page_size: int = 500,
) -> List[Dict[str, Any]]:
    """
    获取行业板块成份股

    API: 29.push2.eastmoney.com/api/qt/clist/get

    Returns:
        [{code, name, price, changePercent, change, volume, amount,
          amplitude, high, low, open, prevClose, turnoverRate, pe, pb}, ...]
    """
    params = {
        "pn": str(page),
        "pz": str(page_size),
        "po": "1",
        "np": "1",
        "ut": EM_UT,
        "fltt": "2",
        "invt": "2",
        "fid": "f3",
        "fs": f"b:{board_code} f:!50",
        "fields": "f12,f14,f2,f3,f4,f5,f6,f7,f15,f16,f17,f18,f8,f9,f23",
    }

    url = f"https://29.push2.eastmoney.com/api/qt/clist/get?{urlencode(params, safe=':+,!')}"
    payload = get_json(url, referer=EM_REFERER, impersonate="auto")

    data = payload.get("data") or {}
    diff = data.get("diff") or []

    if isinstance(diff, dict):
        diff = list(diff.values())

    return [_map_constituent_item(item) for item in diff]


def _map_constituent_item(item: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "code": item.get("f12", ""),
        "name": item.get("f14", ""),
        "price": _float(item, "f2"),
        "changePercent": _float(item, "f3"),
        "change": _float(item, "f4"),
        "volume": _float(item, "f5"),
        "amount": _float(item, "f6"),
        "amplitude": _float(item, "f7"),
        "high": _float(item, "f15"),
        "low": _float(item, "f16"),
        "open": _float(item, "f17"),
        "prevClose": _float(item, "f18"),
        "turnoverRate": _float(item, "f8"),
        "pe": _float(item, "f9"),
        "pb": _float(item, "f23"),
    }


KLT_MAP = {
    "daily": "101",
    "weekly": "102",
    "monthly": "103",
}

FQT_MAP = {
    "none": "0",
    "qfq": "1",  # 前复权
    "hfq": "2",  # 后复权
}


def get_a_stock_kline(
    stock_code: str,
    *,
    klt: str = "daily",
    fqt: str = "qfq",
    start_date: str = "",
    end_date: str = "",
) -> List[Dict[str, Any]]:
    """
    获取 A 股历史 K 线

    API: push2his.eastmoney.com/api/qt/stock/kline/get

    Args:
        stock_code: 股票代码（纯数字，如 600519）
        klt: K 线类型 (daily/weekly/monthly)
        fqt: 复权类型 (none/qfq/hfq)
        start_date: 开始日期 YYYYMMDD
        end_date: 结束日期 YYYYMMDD

    Returns:
        [{date, open, close, high, low, volume, amount, amplitude,
          changePercent, change, turnoverRate}, ...]
    """
    secid = to_eastmoney_secid(stock_code)
    klt_val = KLT_MAP.get(klt, "101")
    fqt_val = FQT_MAP.get(fqt, "1")

    params = {
        "fields1": "f1,f2,f3,f4,f5,f6",
        "fields2": "f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61",
        "ut": KLINE_UT,
        "klt": klt_val,
        "fqt": fqt_val,
        "secid": secid,
        "beg": start_date,
        "end": end_date,
    }

    url = f"https://push2his.eastmoney.com/api/qt/stock/kline/get?{urlencode(params)}"
    payload = get_json(url, referer=EM_REFERER, impersonate="auto")

    data = payload.get("data") or {}
    if data.get("code") != secid.split(".")[-1]:
        return []
    klines_raw = data.get("klines") or []

    result: List[Dict[str, Any]] = []
    for line in klines_raw:
        parts = line.split(",")
        if len(parts) < 11:
            continue
        result.append(
            {
                "date": parts[0],
                "open": _float_str(parts[1]),
                "close": _float_str(parts[2]),
                "high": _float_str(parts[3]),
                "low": _float_str(parts[4]),
                "volume": _float_str(parts[5]),
                "amount": _float_str(parts[6]),
                "amplitude": _float_str(parts[7]),
                "changePercent": _float_str(parts[8]),
                "change": _float_str(parts[9]),
                "turnoverRate": _float_str(parts[10]),
            }
        )

    return result


def _float(obj: Dict[str, Any], key: str, default: float = 0.0) -> float:
    try:
        v = obj.get(key)
        if v is None or v == "-" or v == "":
            return default
        return float(v)
    except (ValueError, TypeError):
        return default


def _float_str(val: str, default: float = 0.0) -> float:
    try:
        if val in ("-", "", None):
            return default
        return float(val)
    except (ValueError, TypeError):
        return default
