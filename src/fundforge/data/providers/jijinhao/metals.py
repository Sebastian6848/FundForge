import datetime
import json
import time
from zoneinfo import ZoneInfo

import requests

from fundforge.data.cache.market import MarketClient
from fundforge.data.cleaning.series import number

SPOT = {"JO_71": "黄金9999", "JO_92233": "现货黄金", "JO_92232": "现货白银"}
RETAIL = {"JO_52683": "中国黄金", "JO_42660": "周大福"}


def _price(value):
    price = number(value)
    return price if price and price > 0 else None


def parse_spot(data):
    result = []
    for code, fallback in (SPOT | RETAIL).items():
        row = data.get(code)
        if not isinstance(row, dict):
            continue
        price = _price(row.get("q63"))
        timestamp = number(row.get("time"))
        if not price or not timestamp or timestamp <= 0:
            continue
        try:
            quoted = datetime.datetime.fromtimestamp(timestamp / 1000, ZoneInfo("Asia/Shanghai"))
        except (ValueError, OSError, OverflowError):
            continue
        previous = _price(row.get("q2"))
        change = price - previous if previous else None
        result.append(
            {
                "name": RETAIL.get(code) or row.get("showName") or fallback,
                "retail": code in RETAIL,
                "price": price,
                "change": round(change, 6) if previous else None,
                "change_pct": f"{change / previous * 100:.2f}%" if previous else None,
                "open": _price(row.get("q1")),
                "high": _price(row.get("q3")),
                "low": _price(row.get("q4")),
                "prev_close": previous,
                "update_time": quoted.strftime("%Y-%m-%d %H:%M:%S"),
                "unit": row.get("unit", ""),
            }
        )
    return result


class MetalsClient(MarketClient):
    def get_gold_realtime(self) -> dict:
        """
        获取实时贵金属价格
        数据源：金投网/集金号

        Returns:
            dict: {'success': bool, 'data': list, 'update_time': str}
        """
        cache_key = "gold_realtime"
        cached = self._get_cache(cache_key)
        if cached:
            return cached

        try:
            headers = {
                "accept": "*/*",
                "referer": "https://quote.cngold.org/gjs/gjhj.html",
                "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/139.0.0.0 Safari/537.36",
            }

            url = "https://api.jijinhao.com/quoteCenter/realTime.htm"
            params = {"codes": ",".join(SPOT | RETAIL), "_": str(int(time.time() * 1000))}

            response = requests.get(url, headers=headers, params=params, timeout=10, verify=False)
            raw = response.text.replace("var quote_json = ", "")
            result = parse_spot(json.loads(raw))
            if not result:
                return {"success": False, "error": "暂无有效现货报价", "data": []}

            data = {
                "success": True,
                "data": result,
                "update_time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            }
            self._set_cache(cache_key, data, "gold_realtime")
            return data

        except (
            requests.RequestException,
            ValueError,
            TypeError,
            KeyError,
            AttributeError,
            OSError,
            OverflowError,
        ) as e:
            return {"success": False, "error": str(e), "data": []}

    # ==================== 黄金历史价格 ====================
    def get_gold_history(self, days: int = 10) -> dict:
        """
        获取黄金历史价格
        数据源：金投网/集金号

        Args:
            days: 获取天数，默认10天

        Returns:
            dict: {'success': bool, 'data': list, 'update_time': str}
        """
        cache_key = f"gold_history_{days}"
        cached = self._get_cache(cache_key)
        if cached:
            return cached

        try:
            headers = {
                "accept": "*/*",
                "referer": "https://quote.cngold.org/gjs/swhj_zghj.html",
                "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
            }

            # 中国黄金基础金价
            url = "https://api.jijinhao.com/quoteCenter/history.htm"
            params = {
                "code": "JO_52683",
                "style": "3",
                "pageSize": str(days),
                "needField": "128,129,70",
                "currentPage": "1",
                "_": int(time.time() * 1000),
            }
            response = requests.get(url, headers=headers, params=params, timeout=10, verify=False)
            data1 = json.loads(response.text.replace("var quote_json = ", ""))["data"]

            # 周大福金价
            params["code"] = "JO_42660"
            response = requests.get(url, headers=headers, params=params, timeout=10, verify=False)
            data2 = json.loads(response.text.replace("var quote_json = ", ""))["data"]

            result = []
            for i in range(len(data1)):
                gold = data1[i]
                t = gold.get("time", 0)
                date = datetime.datetime.fromtimestamp(t / 1000).strftime("%Y-%m-%d") if t else ""

                gold2 = data2[i] if i < len(data2) else {}

                result.append(
                    {
                        "date": date,
                        "china_gold_price": gold.get("q1", "N/A"),
                        "china_gold_change": str(gold.get("q70", "N/A")),
                        "zhoudafu_price": gold2.get("q1", "N/A"),
                        "zhoudafu_change": str(gold2.get("q70", "N/A")),
                    }
                )

            # 按日期倒序（最新的在前）
            result = result[::-1]

            data = {
                "success": True,
                "data": result,
                "update_time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            }
            self._set_cache(cache_key, data, "gold_history")
            return data

        except (
            requests.RequestException,
            ValueError,
            TypeError,
            KeyError,
            AttributeError,
            OSError,
            OverflowError,
        ) as e:
            return {"success": False, "error": str(e), "data": []}


metals = MetalsClient()
