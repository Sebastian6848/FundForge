from datetime import datetime

import requests

from fundforge.core.fund_codes import normalize_fund_code
from fundforge.data.cleaning.series import number as _to_float


def _parse_etf_trade_time(value):
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value
    try:
        num = int(float(value))
        if num > 1000000000:
            return datetime.fromtimestamp(num)
    except Exception:
        pass
    try:
        return datetime.fromisoformat(str(value))
    except Exception:
        return None


def etf_quotes(limit=500):
    field_names = (
        "f12,f14,f2,f441,f402,f4,f3,f5,f6,f17,f15,f16,f18,f7,f8,f10,f30,f31,f32,f38,f21,f20,f297,f124"
    )
    params = {
        "pn": "1",
        "pz": str(max(limit, 100)),
        "po": "1",
        "np": "1",
        "ut": "bd1d9ddb04089700cf9c27f6f7426281",
        "fltt": "2",
        "invt": "2",
        "fid": "f12",
        "fs": "b:MK0021,b:MK0022,b:MK0023,b:MK0024,b:MK0827",
        "fields": field_names,
    }
    rows = []
    source = "eastmoney.push2"
    response = requests.get(
        "https://88.push2.eastmoney.com/api/qt/clist/get",
        params=params,
        timeout=8,
    )
    response.raise_for_status()
    payload = response.json()
    rows = (payload.get("data") or {}).get("diff") or []
    if not rows:
        raise ValueError("empty ETF quotes")
    for row in rows[:limit]:
        yield dict(
            fund_code=normalize_fund_code(row.get("f12")),
            fund_name=row.get("f14"),
            latest_price=_to_float(row.get("f2")),
            iopv=_to_float(row.get("f441")),
            discount_rate=_to_float(row.get("f402")),
            change_amount=_to_float(row.get("f4")),
            change_percent=_to_float(row.get("f3")),
            volume=_to_float(row.get("f5")),
            amount=_to_float(row.get("f6")),
            turnover_rate=_to_float(row.get("f8")),
            fund_share=_to_float(row.get("f38")),
            market_value=_to_float(row.get("f20")),
            trade_time=_parse_etf_trade_time(row.get("f124")),
            source=source,
            fields=field_names.split(","),
        )
