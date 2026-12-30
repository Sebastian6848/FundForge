"""Beijing listings lead Sina's A-share list in ascending symbol order."""

import json

from fundforge.data.cache.http import get
from fundforge.data.cleaning.series import number


def beijing_quotes():
    url = "https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/Market_Center.getHQNodeData"
    rows = {}
    for page in range(1, 21):
        batch = json.loads(get(f"{url}?page={page}&num=100&sort=symbol&asc=1&node=hs_a", ttl=0))
        if not batch:
            raise ValueError("Empty Sina market page")
        for item in batch:
            symbol = item["symbol"]
            if symbol.startswith(("sh", "sz")):
                return list(rows.values())
            code = item["code"]
            if symbol != "bj" + code or len(code) != 6 or not code.isdigit():
                continue
            price = number(item.get("trade"))
            pct = number(item.get("changepercent"))
            cap = number(item.get("mktcap"))
            if (price or 0) > 0 and (cap or 0) > 0 and pct is not None and pct > -100:
                rows[code] = {
                    "code": code,
                    "name": item.get("name") or code,
                    "price": price,
                    "cap": cap * 10000,
                    "pct": pct,
                }
    raise ValueError("Incomplete Sina market pages")
