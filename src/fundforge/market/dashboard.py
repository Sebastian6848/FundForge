"""Cross-sectional returns for online leaderboard samples, separated by share class."""

from concurrent.futures import ThreadPoolExecutor
from statistics import median

from fundforge.data.gateway import gateway

CATEGORIES = {"gp": "股票型", "hh": "混合型", "zs": "指数型", "zq": "债券型", "qdii": "QDII", "fof": "FOF"}
PERIODS = ("1m", "3m", "6m", "1y", "3y")


def group_card(key, name, source, rows, limit):
    items = [
        {
            "fund_code": row["code"],
            "fund_name": row["name"],
            "nav_date": row.get("navDate"),
            "rank": row["rank"],
            **{"return_" + period: row.get("return" + period) for period in PERIODS},
        }
        for row in rows if row.get("return1y") is not None
    ]
    summary = {"total": len(items)}
    for period in PERIODS:
        field = "return_" + period
        values = [item[field] for item in items if item[field] is not None]
        summary[field + "_median"] = round(median(values), 2) if values else None
        summary[field + "_count"] = len(values)
        if period == "1m":
            summary["positive_1m_rate"] = round(100 * sum(v > 0 for v in values) / len(values), 2) if values else None
    return {"key": key, "name": name, "source": source, "summary": summary, "items": items[:limit]}


def fund_dashboard(limit=20):
    def category_card(key):
        result = gateway.rankings(key, "1y", page_size=100, fresh=True)
        return group_card(key, CATEGORIES[key], result["source"], result["data"], limit)

    with ThreadPoolExecutor(max_workers=3) as pool:
        cards = list(pool.map(category_card, CATEGORIES))
    return {
        "cards": [card for card in cards if card["items"]],
        "missing": [card["name"] for card in cards if not card["items"]],
        "limit": limit,
    }
