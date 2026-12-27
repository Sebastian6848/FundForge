import json
import re

from fundforge.data.cache.market import MarketClient

client = MarketClient()


def fetch(count):
    url = f"https://newsapi.eastmoney.com/kuaixun/v1/getlist_102_ajaxResult_{count}_1_.html"
    response = client.session.get(
        url,
        headers={
            "Referer": "https://kuaixun.eastmoney.com/",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        },
        timeout=8,
        verify=False,
    )
    response.raise_for_status()
    text = response.text.strip()
    match = re.search(r"ajaxResult\s*=\s*(\{.*\})\s*;?\s*$", text, re.S)
    payload = json.loads(match.group(1) if match else text)
    news_list = payload.get("LivesList") or payload.get("data") or payload.get("list") or []
    result = []
    for item in news_list:
        result.append(
            {
                "title": item.get("title") or item.get("digest") or item.get("simtitle"),
                "evaluate": "",
                "publish_time": item.get("showtime") or item.get("time") or item.get("ctime"),
                "related_stocks": [],
                "source": "东方财富",
            }
        )
    return result
