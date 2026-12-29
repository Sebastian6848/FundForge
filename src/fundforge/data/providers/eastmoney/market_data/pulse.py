"""Eastmoney topic pools and latest order-flow events."""

import re
from datetime import datetime

from fundforge.data.cleaning.series import number

from .request import get_json

POOLS = {"up": "ZTPool", "broken": "ZBPool", "down": "DTPool"}
EVENTS = {"8193": "大笔买入", "8194": "大笔卖出", "8201": "火箭发射", "8203": "高台跳水"}


def fetch(endpoint, params, key):
    payload = get_json(
        "https://push2ex.eastmoney.com/" + endpoint,
        params=dict(params, ut="7eea3edcaed734bea9cbfc24409ed989"),
        timeout=4,
        max_retries=0,
    )
    rows = payload["data"][key]
    if not isinstance(rows, list) or any(not re.fullmatch("[0-9]{6}", str(r["c"])) for r in rows):
        raise ValueError("Invalid stock data")
    return rows


def clock(value):
    try:
        return datetime.strptime(str(value).zfill(6), "%H%M%S").strftime("%H:%M:%S")
    except ValueError:
        return None


def pool(day, kind):
    rows = fetch(
        "getTopic" + POOLS[kind],
        {
            "date": day.replace("-", ""),
            "Pageindex": 0,
            "pagesize": 10000,
            "dpt": "wz.ztzt",
            "sort": "fund:asc" if kind == "down" else "fbt:asc",
        },
        "pool",
    )
    return [
        {
            "code": str(r["c"]),
            "name": r["n"],
            "industry": r.get("hybk") or "未分类",
            "pct": number(r.get("zdp")),
            "amount": number(r.get("amount")),
            "turnover": number(r.get("hs")),
            "streak": number(r.get("lbc" if kind == "up" else "days")) if kind != "broken" else None,
            "opens": number(r.get("oc" if kind == "down" else "zbc")),
            "limit_time": clock(r.get("fbt" if kind == "broken" else "lbt")),
            "sealed_amount": number(r.get("fund")) if kind != "broken" else None,
        }
        for r in rows
    ]


def events(category):
    event_id = next(key for key, label in EVENTS.items() if label == category)
    rows = fetch(
        "getAllStockChanges",
        {
            "type": event_id,
            "pageindex": 0,
            "pagesize": 100,
            "dpt": "wzchanges",
        },
        "allstock",
    )
    return [
        {
            "code": str(r["c"]),
            "name": r["n"],
            "event": EVENTS[str(r["t"])],
            "time": clock(r.get("tm")),
        }
        for r in rows
        if str(r["t"]) == event_id
    ]
