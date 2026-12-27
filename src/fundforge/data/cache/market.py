import logging
import threading
import time

import requests
import urllib3

try:
    from curl_cffi import requests as curl_requests

    CURL_CFFI_AVAILABLE = True
except ImportError:
    CURL_CFFI_AVAILABLE = False
    curl_requests = None

urllib3.disable_warnings()
logger = logging.getLogger(__name__)


class MarketClient:
    """共享行情请求与缓存"""

    # 内存缓存（带过期时间）
    _cache = {}
    _cache_lock = threading.Lock()

    # 缓存过期时间配置（秒）
    CACHE_TTL = {
        "flash_news": 30,  # 快讯 30秒
        "market_index": 60,  # 市场指数 1分钟
        "indices_intraday": 60,
        "gold_realtime": 60,  # 实时金价 1分钟
        "gold_history": 3600,  # 历史金价 1小时
        "a_volume_7days": 300,  # 7日成交量 5分钟
    }

    def __init__(self):
        self.session = requests.Session()
        # 市场数据接口经常被本机代理配置影响；这里禁用环境代理，避免 ProxyError 导致页面空白。
        self.session.trust_env = False

    def _safe_float(self, value, default=0.0):
        try:
            if value in (None, "", "-", "--"):
                return default
            return float(value)
        except (TypeError, ValueError):
            return default

    def _get_json(self, url, params=None, headers=None, timeout=10):
        """获取 JSON 数据，依次尝试多种网络会话以适配不同网络环境"""
        errors = []

        # 构建多个会话按优先级尝试（env 代理优先，匹配浏览器行为）
        candidates = []
        # 会话1: 使用系统代理（与浏览器行为一致，适合需要代理/VPN 的环境）
        env_session = requests.Session()
        env_session.trust_env = True
        candidates.append(env_session)
        # 会话2: 不使用系统代理（适合直连环境）
        candidates.append(self.session)

        for session in candidates:
            try:
                response = session.get(
                    url,
                    params=params,
                    headers=headers,
                    timeout=timeout,
                    verify=False,
                )
                response.raise_for_status()
                return response.json()
            except Exception as exc:
                errors.append(exc)

        # 会话3: curl_cffi 模拟 Chrome 浏览器指纹（绕过反爬检测）
        if CURL_CFFI_AVAILABLE:
            try:
                response = curl_requests.get(
                    url, params=params, headers=headers, timeout=timeout, verify=False, impersonate="chrome"
                )
                response.raise_for_status()
                return response.json()
            except Exception as exc:
                errors.append(exc)

        raise errors[-1]

    def _short_error(self, error):
        message = str(error)
        if "ProxyError" in message:
            return "市场数据源代理连接失败"
        if "timed out" in message.lower() or "timeout" in message.lower():
            return "市场数据源请求超时"
        if "Connection" in message or "connect" in message.lower():
            return "市场数据源连接失败"
        return message[:120]

    def _get_cache(self, key: str):
        """获取缓存数据"""
        with self._cache_lock:
            if key in self._cache:
                data, expire_time = self._cache[key]
                if time.time() < expire_time:
                    return data
        return None

    def _get_stale_cache(self, key: str):
        """获取已过期缓存，用于外部数据源短暂不可用时兜底展示。"""
        with self._cache_lock:
            cached = self._cache.get(key)
            return cached[0] if cached else None

    def _set_cache(self, key: str, data, ttl_key: str):
        """设置缓存数据"""
        with self._cache_lock:
            ttl = self.CACHE_TTL.get(ttl_key, 60)
            self._cache[key] = (data, time.time() + ttl)
