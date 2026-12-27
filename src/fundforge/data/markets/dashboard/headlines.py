from concurrent.futures import ThreadPoolExecutor

import fundforge.data.providers.bbc.api as bbc
import fundforge.data.providers.cnbc.api as cnbc
import fundforge.data.providers.dowjones.api as dowjones
import fundforge.data.providers.ecb.api as ecb
import fundforge.data.providers.federalreserve.api as federalreserve
import fundforge.data.providers.ft.api as ft
from fundforge.data.cache.dashboard import read


def headlines():
    feeds = {
        "BBC": ("财经", bbc.business_news),
        "BBC 中文": ("中文", bbc.chinese),
        "CNBC": ("财经", cnbc.business_news),
        "MarketWatch": ("市场", dowjones.business_news),
        "华尔街日报": ("市场", dowjones.wsj),
        "金融时报": ("市场", ft.business_news),
        "美联储": ("央行", federalreserve.business_news),
        "欧洲央行": ("央行", ecb.business_news),
    }
    items = {}
    unavailable = []
    with ThreadPoolExecutor(max_workers=len(feeds)) as pool:
        futures = {key: pool.submit(read, ("news", key), fetch, 180) for key, (_, fetch) in feeds.items()}
        for key, future in futures.items():
            rows, stale = future.result()
            if not rows:
                unavailable.append(key)
            for item in rows or []:
                items.setdefault(item["title"].casefold(), dict(item, stale=stale, category=feeds[key][0]))
    return {
        "success": bool(items),
        "data": sorted(items.values(), key=lambda r: r["published"], reverse=True),
        "missing": unavailable,
    }
