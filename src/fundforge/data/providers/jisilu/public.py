"""Public fund endpoints. Only decode data, never execute downloaded JavaScript."""

import json
import re

from fundforge.data.cache.http import get
from fundforge.data.cleaning.funds import percent
from fundforge.data.cleaning.series import number


def qdii_list(region):
    payload = json.loads(get(f"https://www.jisilu.cn/data/qdii/qdii_list/{region}?rp=22"))
    rows = []
    for item in payload["rows"]:
        r = item["cell"]
        if not re.fullmatch(r"[0-9]{6}", str(r.get("fund_id"))):
            continue
        rows.append(
            dict(
                code=r["fund_id"],
                name=r.get("fund_nm"),
                price=number(r.get("price")),
                nav=number(r.get("fund_nav")),
                navDate=r.get("nav_dt"),
                estimate=number(r.get("estimate_value")),
                premium_pct=percent(r.get("discount_rt")),
                index=r.get("index_nm"),
                source="jisilu",
            )
        )
    return rows
