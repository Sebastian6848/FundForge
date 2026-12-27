"""Public fund endpoints. Only decode data, never execute downloaded JavaScript."""

import json

from fundforge.data.cache.http import get
from fundforge.data.cleaning.funds import percent
from fundforge.data.cleaning.series import day, number


def sina_estimate(code):
    url = "https://stock.finance.sina.com.cn/fundInfo/api/openapi.php/FdFundService.getEstimateNetworthPic"
    data = json.loads(get(f"{url}?symbol={code}", ttl=60, referer="https://finance.sina.com.cn/"))["result"][
        "data"
    ]
    points = [
        p
        for p in data.get("networth") or []
        if p.get("symbol") == code and (number(p.get("pre_nav")) or 0) > 0
    ]
    if not points:
        return None
    last = points[-1]
    return dict(
        source="sina",
        net_worth=number(data.get("worth")),
        net_worth_date=day(data["worth_date"]),
        estimate_value=number(last["pre_nav"]),
        estimate_change=percent(last.get("nav_pct")),
        estimate_time=day(last["pre_date"]) + " " + last["min_time"],
    )
