import datetime
import html
import re

from fundforge.data.cache.market import MarketClient
from fundforge.data.providers.baidu.api import news as baidu
from fundforge.data.providers.cls.api import news as cls
from fundforge.data.providers.eastmoney.api import news as eastmoney


class NewsClient(MarketClient):
    def get_flash_news(self, count: int = 20) -> dict:
        """
        获取7x24小时快讯
        数据源：百度股市通、东方财富、财联社

        Args:
            count: 获取快讯数量，默认20条

        Returns:
            dict: {'success': bool, 'data': list, 'update_time': str}
        """
        cache_key = f"flash_news_{count}"
        cached = self._get_cache(cache_key)
        if cached:
            return cached

        errors = []
        merged = []
        fetch_count = max(count * 2, 40)
        for provider in (baidu, eastmoney, cls):
            try:
                merged.extend(provider.fetch(fetch_count))
            except Exception as e:
                errors.append(self._short_error(e))

        result = self._dedupe_sort_news(merged)[:count]
        if result:
            data = {
                "success": True,
                "data": result,
                "update_time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "sources": list(sorted({item.get("source", "") for item in result if item.get("source")})),
            }
            self._set_cache(cache_key, data, "flash_news")
            return data

        stale = self._get_stale_cache(cache_key)
        if stale and stale.get("data"):
            return {**stale, "source": "stale_cache"}
        return {"success": False, "error": "；".join(errors) or "获取快讯失败", "data": []}

    def _news_time_to_text(self, value):
        if not value:
            return ""
        try:
            if isinstance(value, (int, float)) or str(value).isdigit():
                ts = int(value)
                if ts > 10_000_000_000:
                    ts = ts // 1000
                return datetime.datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S")
        except Exception:
            pass
        text = str(value).strip()
        if re.match(r"^\d{4}-\d{1,2}-\d{1,2}\s+\d{1,2}:\d{1,2}", text):
            return text if len(text.split(":")) >= 3 else f"{text}:00"
        if re.match(r"^\d{1,2}:\d{1,2}", text):
            return f"{datetime.datetime.now().strftime('%Y-%m-%d')} {text}:00"
        return text

    def _normalize_news_title(self, title):
        text = html.unescape(str(title or ""))
        text = re.sub(r"<[^>]+>", "", text)
        return re.sub(r"\s+", " ", text).strip()

    def _dedupe_sort_news(self, items):
        seen = set()
        result = []
        for item in items:
            title = self._normalize_news_title(item.get("title"))
            if not title:
                continue
            key = re.sub(r"[^\w\u4e00-\u9fff]+", "", title.lower())[:80]
            if key in seen:
                continue
            seen.add(key)
            result.append(
                {
                    "title": title,
                    "evaluate": item.get("evaluate", ""),
                    "publish_time": self._news_time_to_text(item.get("publish_time")),
                    "related_stocks": item.get("related_stocks") or [],
                    "source": item.get("source", ""),
                }
            )

        def sort_key(item):
            try:
                return datetime.datetime.strptime((item.get("publish_time") or "")[:19], "%Y-%m-%d %H:%M:%S")
            except Exception:
                return datetime.datetime.min

        return sorted(result, key=sort_key, reverse=True)


news = NewsClient()
