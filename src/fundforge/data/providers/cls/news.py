from fundforge.data.cache.market import MarketClient

client = MarketClient()


def fetch(count):
    payload = client._get_json(
        "https://www.cls.cn/nodeapi/telegraphList",
        params={
            "app": "CailianpressWeb",
            "category": "",
            "lastTime": "",
            "last_time": "",
            "os": "web",
            "refresh_type": "1",
            "rn": str(count),
            "sv": "8.4.6",
        },
        headers={
            "Referer": "https://www.cls.cn/telegraph",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        },
        timeout=8,
    )
    data = payload.get("data") or {}
    news_list = data.get("roll_data") or data.get("telegram") or data.get("list") or []
    result = []
    for item in news_list:
        result.append(
            {
                "title": item.get("content") or item.get("title") or item.get("brief"),
                "evaluate": "",
                "publish_time": item.get("ctime") or item.get("time") or item.get("created_at"),
                "related_stocks": [],
                "source": "财联社",
            }
        )
    return result


# ==================== 行业板块排行 ====================
