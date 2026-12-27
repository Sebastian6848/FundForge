from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime

from fundforge.data.cleaning.series import number
from fundforge.data.markets.dashboard.world import supplement
from fundforge.data.markets.news import news
from fundforge.data.markets.sectors import get_market_data_service
from fundforge.data.providers.baidu.api import volume
from fundforge.data.providers.data_bridge.api import DataServiceError
from fundforge.data.providers.data_bridge.api import market as bridge
from fundforge.data.providers.jijinhao.api import metals
from fundforge.data.providers.sina.api import indices as index_client


def get_flash_news(count=30, page=1):
    """
    获取7x24快讯 – DataService first, Python fallback
    GET /api/market/news?count=30&page=1
    """

    try:
        result = bridge.news(count, page)
        if result:
            return result
    except DataServiceError as e:
        print(f"market news: DataService unavailable, using Python provider: {e}")

    return news.get_flash_news(count=count)


def get_sector_constituents(code):
    try:
        items = bridge.constituents(code)
    except DataServiceError:
        items = []
    result = {"success": True, "source": "data_service"}
    if not items:
        result = get_market_data_service().get_industry_constituents(code)
        items = result.get("data", [])
    rows = [
        dict(
            code=item.get("code", ""),
            name=item.get("name", ""),
            price=_safe_float(item.get("price")),
            change_pct=_fmt_pct(item.get("changePercent")),
            market_value=_safe_float(item.get("marketValue")),
            pe=_safe_float(item.get("pe")),
        )
        for item in items
        if isinstance(item, dict)
    ]
    return dict(result, data=rows, total_count=len(rows))


def get_market_index():
    try:
        result = bridge.indices()
    except DataServiceError:
        result = None
    items = [row for row in (result or {}).get("data", []) if (number(row.get("price")) or 0) > 0]
    if not items:
        result = index_client.get_market_index()
        items = [row for row in result.get("data", []) if (number(row.get("price")) or 0) > 0]
    for item in items:
        item.setdefault("source", result.get("source", "data_service"))
    supplement(items)
    if not items:
        return result
    return {"success": True, "data": items, "update_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}


def _safe_float(value) -> float:
    """Convert value to float, returning 0.0 on failure."""
    if value is None or value == "" or value == "-":
        return 0.0
    try:
        return float(value)
    except (ValueError, TypeError):
        return 0.0


def _fmt_pct(value) -> str:
    """Format a number as a signed percentage string."""
    num = _safe_float(value)
    return f"{'+' if num >= 0 else ''}{num:.2f}%"


def sector_rows(limit):
    try:
        rows = bridge.sectors()
    except Exception as exc:
        print(f"research sector summary: DataService unavailable: {exc}")
        try:
            fallback = get_market_data_service().get_industry_boards(page_size=limit)
            fallback_rows = fallback.get("data", []) if isinstance(fallback, dict) else []
            rows = [
                {
                    "code": item.get("code") or "",
                    "name": item.get("name") or "",
                    "changePercent": item.get("raw_change", item.get("change_pct")),
                    "mainNetInflow": item.get("raw_main_inflow", item.get("main_inflow")),
                }
                for item in fallback_rows
                if isinstance(item, dict)
            ]
        except Exception as fallback_exc:
            print(f"research sector summary: fallback unavailable: {fallback_exc}")
            rows = []

    return rows


def get_market_overview() -> dict:
    """
    获取市场概览（汇总所有关键数据）
    并行调用各子接口，减少串行等待时间

    Returns:
        dict: 包含所有市场数据的汇总
    """
    update_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # 并行获取各子数据
    results = {}
    tasks = {
        "market_index": get_market_index,
        "gold_realtime": metals.get_gold_realtime,
        "a_volume_7days": volume.get_a_volume_7days,
    }

    with ThreadPoolExecutor(max_workers=5) as executor:
        futures = {executor.submit(fn): key for key, fn in tasks.items()}
        for future in as_completed(futures):
            key = futures[future]
            try:
                results[key] = future.result(timeout=30)
            except Exception as e:
                print(f"[MarketOverview] fetch {key} failed: {e}")
                results[key] = {"success": False, "error": str(e), "data": []}

    return {
        "success": True,
        "market_index": results.get("market_index"),
        "gold_realtime": results.get("gold_realtime"),
        "a_volume_7days": results.get("a_volume_7days"),
        "update_time": update_time,
    }
