"""Official CSI closing levels, with identity checks for each observation."""

import json
from urllib.parse import urlencode

from fundforge.data.cache.http import get
from fundforge.data.cleaning.series import day, number

INDICES = {
    "300": "000300",
    "total": "H00300",
    "bond": "H11001",
    "tech": "000935",
    "chip": "931865",
    "health": "000933",
    "consumer": "000932",
    "finance": "000934",
}


def closes(key, start, end):
    code = INDICES[key]
    params = urlencode(
        {"indexCode": code, "startDate": start.replace("-", ""), "endDate": end.replace("-", "")}
    )
    rows = json.loads(get("https://www.csindex.com.cn/csindex-home/perf/index-perf?" + params, ttl=3600))[
        "data"
    ]
    points = {}
    for row in rows:
        if row["indexCode"] != code:
            raise ValueError("Wrong index")
        value = number(row.get("close"))
        if value and value > 0:
            points[day(row["tradeDate"])] = value
    return rows[0]["indexNameCnAll"] + " " + code, points
