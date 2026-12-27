from functools import cached_property

try:
    from curl_cffi import requests as curl_requests

    CURL_CFFI_AVAILABLE = True
except ImportError:
    CURL_CFFI_AVAILABLE = False
    curl_requests = None

from fundforge.data.cache.market import MarketClient as BaseClient


class MarketClient(BaseClient):
    @cached_property
    def baidu_session(self):
        """初始化百度股市通会话（使用 curl_cffi 绕过反爬）"""
        if CURL_CFFI_AVAILABLE:
            session = curl_requests.Session(impersonate="chrome")
            session.headers = {
                "accept": "application/vnd.finance-web.v1+json",
                "accept-language": "zh-CN,zh;q=0.9",
                "origin": "https://gushitong.baidu.com",
                "referer": "https://gushitong.baidu.com/",
                "sec-ch-ua": '"Google Chrome";v="143", "Chromium";v="143", "Not A(Brand";v="24"',
                "sec-ch-ua-mobile": "?0",
                "sec-ch-ua-platform": '"Windows"',
                "sec-fetch-dest": "empty",
                "sec-fetch-mode": "cors",
                "sec-fetch-site": "same-site",
                "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36",
            }
            # 预热会话
            try:
                session.get(
                    "https://gushitong.baidu.com/index/ab-000001",
                    headers={"user-agent": session.headers["user-agent"]},
                    timeout=10,
                    verify=False,
                )
            except Exception:
                pass
        else:
            # 降级使用普通 requests
            session = self.session
        return session
