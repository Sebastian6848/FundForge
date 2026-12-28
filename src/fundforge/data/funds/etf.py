import logging
import time

from fundforge.data.cache.queries import QueryCache
from fundforge.data.funds import fund_rankings

_performance = QueryCache()


def etf_performance(max_pages=40, *, cached_only=False):
    """Use a single ranking universe for each refresh, preserving the previous cache on outage."""
    current = _performance.get("etf", allow_stale=cached_only)
    if current is not None or cached_only:
        return current or {}

    new_cache = {}
    source = "auto"
    for page in range(1, max_pages + 1):
        result = fund_rankings.rankings("zs", page=page, page_size=50, source=source)
        if not result["success"]:
            previous = _performance.get("etf", allow_stale=True)
            if previous:
                return previous
            break
        source = result["source"]
        for row in result["data"]:
            if "ETF" not in row["name"]:
                continue
            new_cache[row["code"]] = dict(
                fund_code=row["code"],
                fund_name=row["name"],
                fund_type="ETF",
                nav=row["nav"],
                daily_change=row["daily_return"],
                return_ytd=row["ytd"],
                return_since_inception=row["sinceInception"],
                **{
                    "return_" + period: row["return" + period]
                    for period in ("1w", "1m", "3m", "6m", "1y", "2y", "3y")
                },
            )
        if page * 50 >= result["total_count"]:
            break
        time.sleep(0.25)
    if new_cache:
        _performance.put("etf", new_cache, ttl=7200)
    return new_cache


def etf_quotes(limit=500):
    from fundforge.data.providers.eastmoney.api import etf as eastmoney
    from fundforge.data.providers.sina.api import etf as sina

    try:
        rows = list(eastmoney.etf_quotes(limit))
    except Exception as exc:
        logging.getLogger(__name__).debug("Eastmoney ETF quotes unavailable: %s", exc)
        rows = sina.etf_quotes(limit)
    yield from rows
