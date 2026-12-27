"""Daily turnover, index volume and commodity futures for the market board."""

from concurrent.futures import ThreadPoolExecutor

from fundforge.data.cache.dashboard import read
from fundforge.data.cleaning.series import invalid
from fundforge.data.providers.baidu.api import volume
from fundforge.data.providers.yahoo.api import board

CN = {"total": "沪深北合计", "shanghai": "上海", "shenzhen": "深圳", "beijing": "北京"}
GROUPS = {
    "indices": {
        "HSI": ("恒生指数", "股"),
        "SPX": ("标普 500", "股"),
        "IXIC": ("纳斯达克综合", "股"),
        "N225": ("日经 225", "股"),
    },
    "metals": {
        "GOLD": ("黄金", "美元/盎司"),
        "SILVER": ("白银", "美元/盎司"),
        "COPPER": ("铜", "美元/磅"),
        "PLATINUM": ("铂金", "美元/盎司"),
        "PALLADIUM": ("钯金", "美元/盎司"),
    },
    "energy": {
        "WTI": ("WTI 原油", "美元/桶"),
        "BRENT": ("布伦特原油", "美元/桶"),
        "GAS": ("天然气", "美元/百万英热单位"),
    },
    "crops": {
        "CORN": ("玉米", "美分/蒲式耳"),
        "SOY": ("大豆", "美分/蒲式耳"),
        "WHEAT": ("小麦", "美分/蒲式耳"),
        "COFFEE": ("咖啡", "美分/磅"),
    },
}


def trends(group):
    if group == "cn":
        days, stale = read(("trends", group), volume.turnover, 300)
        rows = [
            {
                "code": key,
                "name": name,
                "unit": "亿元",
                "points": [[d["date"], d[key]] for d in days],
                "stale": stale,
            }
            for key, name in CN.items()
            if days
        ]
        return {"success": bool(rows), "source": "百度股市通", "data": rows, "missing": []}

    if group not in GROUPS:
        raise invalid("Unknown trend group")
    field = "volume" if group == "indices" else "close"

    def load(code):
        points, stale = read(("trends", code, field), lambda: board.daily(code, field), 300)
        name, unit = GROUPS[group][code]
        return {"code": code, "name": name, "unit": unit, "points": points, "stale": stale}

    with ThreadPoolExecutor(max_workers=4) as pool:
        items = list(pool.map(load, GROUPS[group]))
    rows = [r for r in items if r["points"]]
    missing = [r["name"] for r in items if not r["points"]]
    return {"success": bool(rows), "source": "Yahoo Finance", "data": rows, "missing": missing}
