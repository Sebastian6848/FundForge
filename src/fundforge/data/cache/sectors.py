import json
import logging
import threading
import time
from typing import Any, Dict, Optional

from fundforge.core.settings import SECTOR_RANK_CACHE

logger = logging.getLogger(__name__)


class SectorCache:
    # 缓存 TTL（秒）
    CACHE_TTL: Dict[str, int] = {
        "industry_boards": 300,
        "industry_constituents": 300,
    }

    def __init__(self):
        self._cache: Dict[str, Any] = {}
        self._lock = threading.Lock()

    def _cache_get(self, key: str) -> Optional[Any]:
        with self._lock:
            if key in self._cache:
                data, expire = self._cache[key]
                if time.time() < expire:
                    return data
        return None

    def _cache_get_stale(self, key: str) -> Optional[Any]:
        """获取过期缓存（兜底用）"""
        with self._lock:
            entry = self._cache.get(key)
            return entry[0] if entry else None

    def _cache_set(self, key: str, data: Any, ttl_key: str):
        with self._lock:
            ttl = self.CACHE_TTL.get(ttl_key, 60)
            self._cache[key] = (data, time.time() + ttl)

    def _save_sector_cache(self, data: Dict):
        try:
            SECTOR_RANK_CACHE.parent.mkdir(parents=True, exist_ok=True)
            with SECTOR_RANK_CACHE.open("w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
        except (OSError, TypeError, ValueError):
            logger.exception("保存板块缓存失败")

    def _load_sector_cache(self, limit: int) -> Optional[Dict]:
        try:
            with SECTOR_RANK_CACHE.open(encoding="utf-8") as f:
                cached = json.load(f)
            rows = cached.get("data") or []
            if not rows:
                return None
            if any("?" in str(r.get("name") or "") for r in rows):
                return None
            return {**cached, "data": rows[:limit]}
        except Exception:
            return None
