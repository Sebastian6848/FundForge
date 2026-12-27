from .client import MarketClient

client = MarketClient()


def fetch(count):
    url = f"https://finance.pae.baidu.com/selfselect/expressnews?rn={count}&pn=0&tag=A股&finClientType=pc"
    response = client.baidu_session.get(url, timeout=10, verify=False)
    payload = response.json()
    if payload.get("ResultCode") != "0":
        return []
    news_list = payload.get("Result", {}).get("content", {}).get("list", [])
    result = []
    for item in news_list:
        title = item.get("title", "")
        if not title and item.get("content", {}).get("items"):
            title = item["content"]["items"][0].get("data", "")
        entities = item.get("entity", [])
        related_stocks = [
            {
                "code": e.get("code", "").strip(),
                "name": e.get("name", "").strip(),
                "ratio": e.get("ratio", "").strip(),
            }
            for e in entities
            if e.get("code")
        ]
        result.append(
            {
                "title": title,
                "evaluate": item.get("evaluate", ""),
                "publish_time": item.get("publish_time", ""),
                "related_stocks": related_stocks,
                "source": "百度股市通",
            }
        )
    return result
