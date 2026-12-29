"""
基金列表本地缓存服务
从天天基金获取全部基金列表并存储到本地，支持快速本地搜索
"""

import json
import logging
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from fundforge.core.settings import FUND_LIST_CACHE
from fundforge.infrastructure.cache.files import write_json

logger = logging.getLogger(__name__)


class FundListCache:
    """基金列表本地缓存"""

    def __init__(self, cache_file: str | Path = FUND_LIST_CACHE, *, auto_refresh=True):
        self.cache_file = Path(cache_file)
        self.fund_list: List[Dict[str, Any]] = []
        self.last_update: str = ""
        self._load_cache()
        # 如果缓存超过30天，启动时自动更新
        if auto_refresh:
            self._auto_refresh_if_stale()

    def _load_cache(self):
        """从本地文件加载缓存"""
        if self.cache_file.exists():
            try:
                with open(self.cache_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.fund_list = data.get('funds', [])
                    self.last_update = data.get('last_update', '')
                    logger.info(
                        f"[FundListCache] 已加载本地缓存: {len(self.fund_list)} 只基金, 更新时间: {self.last_update}"
                    )
            except Exception as e:
                logger.warning(f"[FundListCache] 加载缓存失败: {e}")
                self.fund_list = []
                self.last_update = ""
        else:
            logger.info("[FundListCache] 本地缓存文件不存在")

    def _save_cache(self):
        """保存缓存到本地文件"""
        try:
            data = {'funds': self.fund_list, 'last_update': self.last_update}
            write_json(self.cache_file, data)
            logger.info(f"[FundListCache] 缓存已保存: {len(self.fund_list)} 只基金")
        except Exception as e:
            logger.warning(f"[FundListCache] 保存缓存失败: {e}")

    def _auto_refresh_if_stale(self):
        """如果缓存超过30天，后台线程自动更新"""
        import threading

        def _refresh():
            try:
                if self.last_update:
                    try:
                        last_dt = datetime.strptime(self.last_update[:10], '%Y-%m-%d')
                        delta = datetime.now() - last_dt
                        if delta.days < 30:
                            return  # 不到30天，不更新
                    except ValueError:
                        pass
                logger.info(f"[FundListCache] 缓存过期(>{30}天)，后台更新中...")
                self.update_from_api()
            except Exception as e:
                logger.warning(f"[FundListCache] 自动更新失败: {e}")

        t = threading.Thread(target=_refresh, daemon=True)
        t.start()

    def update_from_api(self) -> Dict[str, Any]:
        """
        从天天基金API获取全部基金列表并更新本地缓存
        返回更新结果信息
        """
        logger.info("[FundListCache] 开始从API获取基金列表...")

        try:
            from fundforge.data.providers.eastmoney.api import catalog
            result = catalog.fetch()
            if not result["success"]:
                return result
            self.fund_list = result["funds"]
            self.last_update = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            self._save_cache()

            return {"success": True, "count": len(self.fund_list), "last_update": self.last_update}

        except Exception as e:
            logger.warning(f"[FundListCache] 更新失败: {e}")
            return {"success": False, "error": str(e)}

    def search(self, keyword: str, limit: int = 20) -> List[Dict[str, Any]]:
        """
        在本地缓存中搜索基金
        支持按代码、名称、拼音搜索
        """
        if not keyword or not self.fund_list:
            return []

        keyword = str(keyword).strip()
        keyword_lower = keyword.lower()
        padded_keyword = keyword.zfill(6) if re.match(r'^\d{1,6}$', keyword) else keyword
        results = []

        for fund in self.fund_list:
            # 优先匹配代码（精确匹配开头）
            if fund['CODE'].startswith(keyword) or fund['CODE'].startswith(padded_keyword):
                results.append({**fund, '_score': 100})
                continue

            # 匹配名称
            if keyword in fund['NAME']:
                results.append({**fund, '_score': 80})
                continue

            # 匹配拼音缩写
            if keyword_lower in fund.get('SHORTNAME', '').lower():
                results.append({**fund, '_score': 60})
                continue

            # 匹配全拼
            if keyword_lower in fund.get('PINYIN', '').lower():
                results.append({**fund, '_score': 40})
                continue

        # 按匹配分数排序
        results.sort(key=lambda x: (-x['_score'], x['CODE']))

        # 移除评分字段并限制数量
        return [{k: v for k, v in item.items() if k != '_score'} for item in results[:limit]]

    def get_status(self) -> Dict[str, Any]:
        """获取缓存状态"""
        return {
            "count": len(self.fund_list),
            "last_update": self.last_update,
            "has_cache": len(self.fund_list) > 0,
        }


# 单例模式
_fund_list_cache = None


def get_fund_list_cache(*, cached_only=False) -> FundListCache:
    """获取基金列表缓存单例"""
    global _fund_list_cache
    if _fund_list_cache is None:
        if cached_only:
            return FundListCache(auto_refresh=False)
        _fund_list_cache = FundListCache()
    return _fund_list_cache


def load_fund_types():
    """Read local fund types without starting a network refresh."""
    try:
        if FUND_LIST_CACHE.exists():
            data = json.loads(FUND_LIST_CACHE.read_text(encoding="utf-8"))
            return {row["CODE"]: row.get("TYPE") for row in data.get("funds", []) if row.get("CODE")}
    except Exception as exc:
        logger.warning(f"Error loading fund type cache: {exc}")
    return {}
