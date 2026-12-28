from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

from fundforge.core.errors import ServiceError
from fundforge.data.gateway import gateway
from fundforge.market.dashboard import CATEGORIES, fund_dashboard
from fundforge.market.etf import etf_tracking
from fundforge.market.industry import industry_performance
from fundforge.market.sectors import _build_research_sector_summary


def market_stats(board=None):
    board = board if board is not None else fund_dashboard()
    return {
        "group_stats": [
            {"key": card["key"], "name": card["name"], "source": card["source"], **card["summary"]}
            for card in board["cards"]
        ],
        "missing": board["missing"],
    }


def get_research_dashboard(limit=5, etf_limit=80):
    limit = max(1, min(limit, 100))
    with ThreadPoolExecutor(max_workers=3) as pool:
        etfs = pool.submit(etf_tracking, max(10, min(etf_limit, 300)))
        themes = pool.submit(industry_performance, limit)
        board = fund_dashboard(limit)
    return {
        "market_stats": market_stats(board),
        "fund_dashboard": board,
        "etf_tracking": etfs.result(),
        "industry_performance": themes.result(),
        "updated_at": datetime.now().isoformat(),
        "data_source": {"primary": "network"},
    }


def sector_summary(limit=50):
    return _build_research_sector_summary(limit=max(10, min(limit, 200)))


def ranking_overlap(category="gp", period="1m"):
    """Compare two top-100 lists from one provider, keyed by fund share code."""
    if category not in CATEGORIES or period not in {"1m", "3m", "6m"}:
        raise ServiceError({"error": "不支持的基金类型或周期"}, 400)

    def fetch(horizon, source="auto"):
        board = gateway.rankings(category, horizon, page_size=100, source=source, fresh=True)
        if not board["success"]:
            raise ServiceError({"error": "无法获取同一来源的两期榜单，请稍后重试"}, 503)
        return board

    short = fetch(period)
    annual = fetch("1y", short["source"])
    rows = {}
    for board, horizon, prefix in ((short, period, "short"), (annual, "1y", "annual")):
        field = "return" + horizon
        for item in board["data"]:
            if item.get(field) is None:
                continue
            row = rows.setdefault(item["code"], {
                "code": item["code"],
                "name": item["name"],
                "short_rank": None,
                "annual_rank": None,
                "short_return": item.get("return" + period),
                "annual_return": item.get("return1y"),
                "short_date": None,
                "annual_date": None,
            })
            row[prefix + "_rank"] = item["rank"]
            row[prefix + "_return"] = item[field]
            row[prefix + "_date"] = item.get("navDate")
    return {"source": short["source"], "category": category, "period": period, "items": list(rows.values())}
