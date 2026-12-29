import json
import logging
from typing import Any, Dict, Optional

from fundforge.core.settings import SECTOR_RANK_CACHE
from fundforge.infrastructure.cache.files import write_json

from .queries import QueryCache

logger = logging.getLogger(__name__)


class SectorCache:
    # 缓存 TTL（秒）
    CACHE_TTL: Dict[str, int] = {
        "industry_boards": 300,
        "industry_constituents": 300,
    }

    def __init__(self):
        self._cache = QueryCache()

    def _cache_get(self, key: str):
        return self._cache.get(key)

    def _cache_get_stale(self, key: str):
        return self._cache.get(key, allow_stale=True)

    def _cache_set(self, key: str, data: Any, ttl_key: str):
        self._cache.put(key, data, self.CACHE_TTL.get(ttl_key, 60))

    def _save_sector_cache(self, data: Dict):
        try:
            write_json(SECTOR_RANK_CACHE, data)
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
