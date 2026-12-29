"""DataGateway 的行业板块采集和缓存。"""

import logging
import os
from datetime import datetime, timedelta, timezone
from functools import cache
from typing import Any, Dict, List

from fundforge.data.cache.sectors import SectorCache
from fundforge.data.providers.eastmoney.api import market as em
from fundforge.data.providers.sse.api import calendar
from fundforge.infrastructure.http.errors import MarketDataError

logger = logging.getLogger(__name__)


def _akshare_disabled() -> bool:
    """Check if akshare fallback should be skipped.

    Set DISABLE_AKSHARE_FALLBACK=1 env var to bypass akshare.
    """
    if os.environ.get("DISABLE_AKSHARE_FALLBACK") == "1":
        return True
    return False


class MarketDataService(SectorCache):
    """
    市场数据服务（单例）

    - DataGateway → 板块数据源
    - 内置内存缓存 + 文件缓存兜底
    """

    def get_industry_boards(
        self,
        *,
        page: int = 1,
        page_size: int = 500,
        use_cache: bool = True,
    ) -> Dict[str, Any]:
        """
        获取行业板块列表

        兜底顺序：内存缓存 → AKShare → 过期缓存 → 文件缓存
        """
        cache_key = f"boards_{page}_{page_size}"
        if use_cache:
            cached = self._cache_get(cache_key)
            if cached:
                return cached

        data_date = self._last_trading_date()
        boards: List[Dict] = []
        source = ""

        # 同一 SDK 依次访问同花顺和东财。
        try:
            boards, source = self._get_boards_akshare(page_size)
            if boards:
                logger.info("板块数据来自 %s，共 %d 条", source, len(boards))
        except Exception as exc:
            logger.warning(f"[MarketData] akshare 板块列表失败: {exc}")

        # 缓存兜底
        if not boards:
            stale = self._cache_get_stale(cache_key)
            if stale and stale.get("data"):
                stale["source"] = "stale_cache"
                stale["is_stale"] = True
                return stale
            file_cached = self._load_sector_cache(page_size)
            if file_cached:
                file_cached["source"] = "file_cache"
                file_cached["is_stale"] = True
                self._cache_set(cache_key, file_cached, "industry_boards")
                return file_cached
            # 无数据
            return {
                "success": False,
                "data": [],
                "error": "获取板块列表失败",
            }

        # 统一板块字段
        result = {
            "success": True,
            "data": [_format_board(b) for b in boards],
            "total_count": len(boards),
            "update_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "data_date": data_date,
            "source": source,
        }
        self._cache_set(cache_key, result, "industry_boards")
        self._save_sector_cache(result)
        return result

    def get_industry_constituents(
        self,
        board_code: str,
        *,
        page: int = 1,
        page_size: int = 500,
        use_cache: bool = True,
    ) -> Dict[str, Any]:
        """获取行业板块成份股（East Money 失败时降级 akshare）"""
        cache_key = f"constituents_{board_code}_{page}_{page_size}"
        if use_cache:
            cached = self._cache_get(cache_key)
            if cached:
                return cached

        stocks: List[Dict] = []
        source = ""

        # 方案 1: East Money
        try:
            stocks = em.get_industry_constituents(board_code, page=page, page_size=page_size)
            source = "eastmoney"
        except MarketDataError as exc:
            logger.warning(f"[MarketData] 板块 {board_code} 成份股 East Money 失败: {exc}")

        # 方案 2: akshare
        if not stocks:
            try:
                stocks = self._get_constituents_akshare(board_code, page_size)
                source = "ths"
            except Exception as exc:
                logger.warning(f"[MarketData] 板块 {board_code} 成份股 akshare 失败: {exc}")

        if not stocks:
            stale = self._cache_get_stale(cache_key)
            if stale and stale.get("data"):
                stale["is_stale"] = True
                return stale
            return {"success": False, "data": [], "error": "获取成份股失败"}

        result = {
            "success": True,
            "data": stocks,
            "total_count": len(stocks),
            "update_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "source": source,
        }
        self._cache_set(cache_key, result, "industry_constituents")
        return result

    def _get_boards_akshare(self, limit: int) -> tuple[list[dict], str]:
        """通过 akshare 获取板块（备选），提取包括主力资金在内的全部可用字段"""
        if _akshare_disabled():
            return [], ""
        from fundforge.data.providers.eastmoney.api import sectors as eastmoney
        from fundforge.data.providers.ths.api import sectors as ths

        for name, provider in (("ths", ths), ("eastmoney", eastmoney)):
            try:
                rows = provider.boards(limit)
                if rows:
                    return rows, name
            except Exception:
                continue
        return [], ""

    def _get_constituents_akshare(self, board_code: str, limit: int) -> List[Dict]:
        from fundforge.data.providers.ths.api import sectors

        if _akshare_disabled():
            return []
        try:
            return sectors.constituents(board_code, limit)
        except Exception:
            return []

    def _last_trading_date(self) -> str:
        now = datetime.now(timezone(timedelta(hours=8)))
        day = now.date()
        minutes = now.hour * 60 + now.minute
        if minutes < 9 * 60 + 30:
            day -= timedelta(days=1)
        return calendar().date_to_session(day, direction="previous").date().isoformat()


@cache
def get_market_data_service() -> MarketDataService:
    return MarketDataService()


def _format_board(b: Dict[str, Any]) -> Dict[str, Any]:
    """将数据源字段映射为板块行情"""
    raw_change = b.get("changePercent")
    raw_inflow = b.get("mainNetInflow")
    raw_amount = b.get("amount")
    inflow_pct = b.get("mainNetInflowPercent")
    if inflow_pct is None and raw_amount and raw_inflow is not None:
        inflow_pct = raw_inflow / raw_amount * 100

    return {
        "name": b.get("name", ""),
        "code": b.get("code", ""),
        "change_pct": f"{round(raw_change, 2)}%" if raw_change is not None else None,
        "main_inflow": _format_amount_yi(raw_inflow) if raw_inflow is not None else None,
        "main_inflow_pct": f"{round(inflow_pct, 2)}%" if inflow_pct is not None else None,
        "raw_change": raw_change,
        "raw_main_inflow": raw_inflow,
        "rise_count": b.get("riseCount"),
        "fall_count": b.get("fallCount"),
        "leading_stock": b.get("leadingStock", ""),
        "leading_pct": b.get("leadingStockChangePercent"),
    }


def _format_amount_yi(value: float) -> str:
    if not value:
        return "0亿"
    return f"{round(value / 1e8, 2)}亿"
