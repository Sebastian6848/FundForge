import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

from .indices import indices
from .metals import metals
from .volume import volume


def get_market_overview() -> dict:
    """
    获取市场概览（汇总所有关键数据）
    并行调用各子接口，减少串行等待时间

    Returns:
        dict: 包含所有市场数据的汇总
    """
    update_time = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # 并行获取各子数据
    results = {}
    tasks = {
        "market_index": indices.get_market_index,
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
