import datetime
import json
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests

from fundforge.data.cache.market import MarketClient

logger = logging.getLogger(__name__)


class IndexClient(MarketClient):
    def get_market_index(self) -> dict:
        """
        获取市场指数汇总（A股主要指数 + 全球指数）
        数据源：新浪财经 (Sina Finance)

        Returns:
            dict: {'success': bool, 'data': list, 'update_time': str}
        """
        cache_key = "market_index"
        cached = self._get_cache(cache_key)
        if cached:
            return cached

        try:
            result = self._get_market_index_sina()
            if result:
                data = {
                    "success": True,
                    "data": result,
                    "update_time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "source": "sina",
                }
                self._set_cache(cache_key, data, "market_index")
                return data
            return {"success": False, "error": "获取指数数据失败", "data": []}
        except Exception as e:
            stale = self._get_stale_cache(cache_key)
            if stale and stale.get("data"):
                stale = {**stale, "source": "stale_cache"}
                return stale
            return {"success": False, "error": self._short_error(e), "data": []}

    def _get_market_index_sina(self) -> list:
        """新浪指数兜底；如果网络仍不可用，返回结构稳定的占位行情。"""
        code_map = [
            # A股核心指数
            ("sh000001", "上证指数", "A股"),
            ("sz399001", "深证成指", "A股"),
            ("sz399006", "创业板指", "A股"),
            ("sz399005", "中小100", "A股"),
            ("sh000300", "沪深300", "A股"),
            ("sh000016", "上证50", "A股"),
            ("sh000688", "科创50", "A股"),
            # 港股
            ("hkHSI", "恒生指数", "港股"),
            ("hkHSCEI", "国企指数", "港股"),
            ("hkHSTECH", "恒生科技", "港股"),
            # 美股
            ("gb_ixic", "纳斯达克", "美股"),
            ("gb_dji", "道琼斯", "美股"),
            ("gb_inx", "标普500", "美股"),
            # 全球
            ("b_NKY", "日经225", "全球"),
            ("b_KS11", "韩国综合", "全球"),
            ("b_UKX", "英国富时100", "全球"),
            ("b_DAX", "德国DAX", "全球"),
            ("b_CAC", "法国CAC40", "全球"),
            ("b_SENSEX", "印度SENSEX", "全球"),
        ]
        try:
            url = "https://hq.sinajs.cn/list=" + ",".join(code for code, _, _ in code_map)
            headers = {
                "Referer": "https://finance.sina.com.cn/",
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            }
            response = self.session.get(url, headers=headers, timeout=8, verify=True)
            response.raise_for_status()
            response.encoding = "gbk"  # Sina 返回 GBK 编码，必须显式设置
            text = response.text
            result = []
            now = datetime.datetime.now()
            for code, fallback_name, market in code_map:
                marker = f'var hq_str_{code}="'
                start = text.find(marker)
                if start < 0:
                    continue
                start += len(marker)
                end = text.find('";', start)
                payload = text[start:end]
                parts = payload.split(",")
                if len(parts) < 4:
                    continue

                prev_close = None
                if code.startswith(("sh", "sz")):
                    name = parts[0] or fallback_name
                    price = self._safe_float(parts[3])
                    prev_close = self._safe_float(parts[2])
                    pct = ((price - prev_close) / prev_close * 100) if prev_close else 0.0
                elif code.startswith("hk"):
                    name = fallback_name
                    price = self._safe_float(parts[6] if len(parts) > 6 else parts[3])
                    pct = self._safe_float(parts[8] if len(parts) > 8 else 0)
                else:
                    # b_* 全球指数 / gb_* 美股指数
                    name = fallback_name
                    # b_*: parts[1]=price, parts[2]=涨跌额, parts[3]=涨跌幅%
                    # gb_*: parts[1]=price, parts[2]=涨跌幅%
                    if code.startswith("b_"):
                        price = self._safe_float(parts[1] if len(parts) > 1 else 0)
                        pct = self._safe_float(parts[3] if len(parts) > 3 else 0)
                    else:
                        price = self._safe_float(parts[1] if len(parts) > 1 else 0)
                        pct = self._safe_float(parts[2] if len(parts) > 2 else 0)

                    # 检测数据新鲜度
                    data_date_str = ""
                    if code.startswith("b_") and len(parts) > 6:
                        # b_*: parts[6] = YYYY-MM-DD
                        data_date_str = parts[6].strip()[:10]
                    elif code.startswith("gb_") and len(parts) > 3:
                        # gb_*: parts[3] = YYYY-MM-DD HH:MM:SS
                        data_date_str = parts[3].strip()[:10]

                    if data_date_str:
                        try:
                            data_date = datetime.datetime.strptime(data_date_str, "%Y-%m-%d")
                            calendar_days_old = (now - data_date).days
                            # 计算交易日数量：排除周末（粗估每个周末2天）
                            weeks = calendar_days_old // 7
                            trading_days_old = calendar_days_old - (weeks * 2)
                            # 全球指数可能在非交易日不更新，5个交易日(约1周)内视为有效
                            if trading_days_old > 5:
                                # 数据确实过期，但仍显示最后可用数据而不是归零
                                # 归零会让用户以为市场暴跌，不如显示历史数据
                                logging.info(
                                    f"[Sina] {fallback_name} 数据日期 {data_date_str} "
                                    f"({calendar_days_old}天前/{trading_days_old}交易日)，数据可能陈旧但仍显示"
                                )
                        except ValueError:
                            pass

                result.append(
                    {
                        "code": code,
                        "name": name,
                        "price": f"{price:.2f}" if price else "-",
                        "change_pct": f"{'+' if pct >= 0 else ''}{pct:.2f}%",
                        "market": market,
                        "raw_change": pct,
                        "prev_close": prev_close,
                    }
                )
            if result:
                return result
        except Exception:
            pass
        return []

    def _get_sina_intraday(self, code: str) -> list:
        """
        获取新浪财经5分钟K线数据作为分时走势
        code: sh000001 (上证), sz399001 (深证), sh000300 (沪深300)
        比腾讯 web.ifzq.gtimg.cn 快 10x+，响应在 200ms 内
        """
        try:
            url = "https://quotes.sina.cn/cn/api/jsonp_v2.php/var%20_s=/CN_MarketDataService.getKLineData"
            params = {"symbol": code, "scale": "5", "ma": "no", "datalen": "240"}
            headers = {
                "Referer": "https://finance.sina.com.cn/",
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            }
            response = requests.get(url, params=params, headers=headers, timeout=8)
            text = response.text

            # 去掉 JSONP 包装: var _s=([...]);
            json_start = text.find("([")
            json_end = text.rfind("])")
            if json_start < 0 or json_end < 0:
                return []
            json_str = text[json_start + 1 : json_end + 1]
            data = json.loads(json_str)

            # 取昨收价（从市场指数总览缓存）
            pre_close = 0
            index_cache = self._get_cache("market_index")
            if index_cache and index_cache.get("data"):
                for item in index_cache["data"]:
                    if item.get("code") == code:
                        pre_close = item.get("prev_close", 0) or 0
                        break

            result = []
            for point in data:
                day = point.get("day", "")
                close_price = float(point.get("close", 0))
                volume = point.get("volume", "-")

                # 时间格式: "2026-06-24 09:35:00" -> "09:35"
                time_part = day.split(" ")[-1] if " " in day else day
                time_str = time_part[:5]  # "09:35"

                change = 0
                change_pct = "0.00%"
                if pre_close:
                    change = round(close_price - pre_close, 2)
                    pct = (change / pre_close) * 100
                    change_pct = f"{round(pct, 2)}%"

                result.append(
                    {
                        "time": time_str,
                        "price": str(close_price),
                        "change": f"{'+' if change > 0 else ''}{change}",
                        "change_pct": change_pct,
                        "volume": str(volume),
                    }
                )
            return result
        except Exception as e:
            logger.warning(f"Error fetching sina intraday for {code}: {e}")
            return []

    def get_indices_intraday(self) -> dict:
        """
        获取多指数分时数据（上证、深证、沪深300）
        数据源：新浪财经5分钟K线（quotes.sina.cn，比腾讯快10x+）

        Returns:
            dict: {'sh': [], 'sz': [], 'hs300': [], 'update_time': str}
        """
        cache_key = "indices_intraday"
        cached = self._get_cache(cache_key)
        if cached:
            return cached

        # 先预热指数缓存（获取昨收价用于涨跌幅计算）
        self.get_market_index()

        targets = {
            "sh": "sh000001",
            "sz": "sz399001",
            "hs300": "sh000300",
        }
        intraday = {key: [] for key in targets}
        with ThreadPoolExecutor(max_workers=3) as executor:
            futures = {executor.submit(self._get_sina_intraday, code): key for key, code in targets.items()}
            for future in as_completed(futures):
                key = futures[future]
                try:
                    intraday[key] = future.result(timeout=5)
                except Exception as e:
                    logger.warning(f"Error fetching intraday index {key}: {e}")

        data = {
            "success": True,
            "data": {"sh": intraday["sh"], "sz": intraday["sz"], "hs300": intraday["hs300"]},
            "update_time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
        self._set_cache(cache_key, data, "indices_intraday")  # TTL 1分钟
        return data


indices = IndexClient()
