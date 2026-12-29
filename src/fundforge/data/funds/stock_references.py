"""对已标准化的持仓代码批量补充名称与交易所。"""

import logging
from threading import Lock

from fundforge.data.cache.stocks import StockCache
from fundforge.data.providers.biying.api import stocks as biying
from fundforge.data.providers.data_bridge.api import stock_references
from fundforge.data.providers.mairui.api import stocks as mairui

_cache = None
_lock = Lock()


def _fetch_directory():
    return {**biying.fetch(), **mairui.fetch()}


def _directory():
    global _cache
    with _lock:
        if _cache is None:
            _cache = StockCache(_fetch_directory)
        return _cache.stock_details


def enrich_holdings(detail):
    rows = ((detail or {}).get("portfolio") or {}).get("stock_codes") or []
    missing = [r for r in rows if isinstance(r, dict) and r.get("code") and not r.get("name")]
    if not missing:
        return detail
    codes = list(dict.fromkeys(r["code"] for r in missing))
    try:
        references = stock_references(codes)
    except Exception:
        logging.getLogger(__name__).warning("股票参考信息不可用，使用本地名录", exc_info=True)
        references = {}
    for row in missing:
        code = row["code"]
        info = references.get(code) or _directory().get(code) or {}
        row["name"] = info.get("name") or code
        row["market"] = _normalize_market(info.get("market"), code)
    return detail


def _normalize_market(market: str, code: str = "") -> str:
    """将各种来源的交易所标识统一为中文显示名。

    支持: sh/sz/bj/hk 短码 → 上交所/深交所/北交所/港交所
          中文名原样返回
          美股代码(字母组成) → 美股
    """
    if not market or str(market).strip() in ("", "--", "None", "null"):
        market = ""
    else:
        market = str(market).strip()

    # 已是标准中文名，直接返回
    if market in ("上交所", "深交所", "北交所", "港交所", "美股"):
        return market

    market_lower = market.lower()
    mapping = {
        "sh": "上交所",
        "shanghai": "上交所",
        "sz": "深交所",
        "shenzhen": "深交所",
        "bj": "北交所",
        "beijing": "北交所",
        "hk": "港交所",
        "hongkong": "港交所",
        "hong kong": "港交所",
        "us": "美股",
        "nasdaq": "美股",
        "nyse": "美股",
        "amex": "美股",
    }
    if market_lower in mapping:
        return mapping[market_lower]

    # 中文但不在已知列表 → 尝试匹配
    for keyword, label in [
        ("上海", "上交所"),
        ("深圳", "深交所"),
        ("北京", "北交所"),
        ("香港", "港交所"),
    ]:
        if keyword in market:
            return label

    # DataService 可能返回空 market；尝试从代码推断
    if not market and code:
        code_str = str(code).strip()
        # 包含字母的代码（如 AAPL, NVDA10, TCEHY）→ 美股/境外
        if not code_str.isdigit():
            return "美股"

    # 无法识别但非空 → 保留原值
    return market if market else "--"
