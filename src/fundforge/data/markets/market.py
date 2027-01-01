"""Market capabilities shared by all transports."""

import os
import re

from fundforge.analytics.technical import technical_bars
from fundforge.data.cache.queries import QueryCache
from fundforge.data.cleaning import listings as world
from fundforge.data.cleaning.equity import market
from fundforge.data.cleaning.series import (
    bounds,
    invalid,
    is_mainland,
    minute_series,
    quote,
    select,
    series,
    symbol,
)
from fundforge.data.markets import overview, prices
from fundforge.data.markets.dashboard import headlines, heatmap, sessions, stocks, trends
from fundforge.data.markets.dashboard import world as global_board
from fundforge.data.markets.equities import EquityResearch, choose
from fundforge.data.markets.sectors import get_market_data_service
from fundforge.data.providers.baidu.api import volume
from fundforge.data.providers.jijinhao.api import metals
from fundforge.data.providers.nasdaq.api import equity as nasdaq
from fundforge.data.providers.sina.api import indices
from fundforge.data.providers.stockanalysis.api import equity as stockanalysis
from fundforge.data.providers.tencent.api import minute_prices as tencent_minutes
from fundforge.data.providers.tradingview.api import equity as tradingview
from fundforge.data.providers.yahoo.api import minute_prices as yahoo_minutes


class MarketGateway(EquityResearch):
    def __init__(self):
        self._queries = QueryCache()

    def _query(self, key, candidates, normalize, refresh, ttl=60):
        if not refresh:
            cached = self._queries.get(key)
            if cached is not None:
                return cached
        result = select(candidates, normalize)
        # Distinguish transport identifiers from the underlying feed.
        result["upstream"] = {"akshare_sina": "sina", "yfinance": "yahoo"}.get(
            result["source"], result["source"]
        )
        if result["success"]:
            self._queries.put(key, result, ttl)
        return result

    def quote(self, code: str, *, source: str = "auto", refresh: bool = False) -> dict:
        ticker = symbol(code)
        sources = []
        if is_mainland(ticker):
            sources.extend(
                [
                    ("tencent", lambda: prices.tencent_quote(ticker)),
                    ("sina", lambda: prices.sina_quote(ticker)),
                    ("eastmoney", lambda: prices.eastmoney_quote(ticker)),
                ]
            )
        elif ticker.endswith(".HK"):
            sources.extend(
                [
                    ("tencent", lambda: prices.hk_quote(ticker)),
                    ("sina", lambda: prices.overseas_sina_quote(ticker)),
                    ("eastmoney", lambda: prices.eastmoney_quote(ticker)),
                ]
            )
        elif re.fullmatch("[A-Z]{1,6}", ticker):
            sources.append(("tencent", lambda: prices.us_quote(ticker)))
            sources.append(("sina", lambda: prices.overseas_sina_quote(ticker)))
        if market(ticker) == "US":
            sources.append(("nasdaq", lambda: nasdaq.quote(ticker)))
        sources.append(("yfinance", lambda: prices.yahoo_quote(ticker)))
        if tradingview.supports(ticker):
            sources.append(("tradingview", lambda: tradingview.quote(ticker)))
        return dict(
            self._query(
                ("quote", ticker, source), choose(sources, source), lambda row: quote(row, ticker), refresh
            ),
            symbol=ticker,
        )

    def stock_intraday(self, code: str, *, source: str = "auto", refresh: bool = False) -> dict:
        """Latest session, unadjusted minute prices in local exchange time. Volume in shares."""
        ticker = symbol(code)
        sources = []
        if is_mainland(ticker) or ticker.endswith(".HK"):
            sources.append(("tencent", lambda: tencent_minutes(ticker)))
        sources.append(("yfinance", lambda: yahoo_minutes(ticker)))
        result = self._query(
            ("stock_intraday", ticker, source), choose(sources, source), minute_series, refresh, ttl=30
        )
        return dict(result, symbol=ticker, currency=world.listing_currency(ticker), period="1m", adjust="none")

    def kline(
        self,
        code: str,
        period: str = "daily",
        adjust: str = "qfq",
        start_date: str = "",
        end_date: str = "",
        *,
        source: str = "auto",
        refresh: bool = False,
        technical: bool = False,
    ) -> dict:
        ticker = symbol(code)
        start, end = bounds(start_date, end_date)
        if period not in ("daily", "weekly", "monthly") or adjust not in ("none", "qfq", "hfq"):
            raise invalid("Invalid period or adjustment")
        args = ticker, period, adjust, start, end
        sources = []
        ak = os.getenv("DISABLE_AKSHARE_FALLBACK") != "1"
        if is_mainland(ticker):
            for vendor in ("tencent", "eastmoney"):
                sources.append((vendor, lambda s=vendor: prices.mainland_bars(s, *args)))
        elif ticker.endswith(".HK"):
            sources.append(("tencent", lambda: prices.hk_bars(*args)))
            sources.append(("eastmoney", lambda: prices.eastmoney_hk_bars(*args)))
        if ak and (is_mainland(ticker) or ticker.endswith(".HK")):
            # Prefer full history over a one-session Beijing snapshot or missing STAR adjustments.
            position = 0 if ticker.startswith(("bj", "sh688", "sh689")) else len(sources)
            sources.insert(position, ("akshare_sina", lambda: prices.sina_bars(ticker, period, adjust)))
        if is_mainland(ticker) and ticker[:2] != "bj":
            sources.append(("baostock", lambda: prices.bao_bars(*args)))
        if adjust != "hfq":
            sources.append(("yfinance", lambda: prices.yahoo_bars(*args)))
            if re.fullmatch("[A-Z]{1,6}", ticker):
                sources.append(("tencent", lambda: prices.us_bars(*args)))
            if period == "daily" and (stockanalysis.supports(ticker) or market(ticker) == "US"):
                sources.append(("stockanalysis", lambda: stockanalysis.bars(ticker, adjust, start, end)))
        if not sources:
            raise invalid("Unsupported adjustment for this market")
        result = self._query(
            (*args, source), choose(sources, source), lambda rows: series(rows, start, end), refresh
        )
        if technical and result.get("data"):
            result = dict(result, data=technical_bars(result["data"]))
        return dict(
            result,
            symbol=ticker,
            currency=world.listing_currency(ticker),
            period=period,
            adjust=adjust,
            adjustment_basis="yahoo_auto_adjust"
            if adjust == "qfq" and result["source"] == "yfinance"
            else "adjusted_close_ratio"
            if adjust == "qfq" and result["source"] == "stockanalysis"
            else adjust,
        )

    @staticmethod
    def sectors(limit=90):
        limit = max(1, min(limit, 120))
        result = get_market_data_service().get_industry_boards(page_size=limit)
        rows = [
            dict(row, raw_main_inflow=row["raw_main_inflow"] / 1e8 if row.get("raw_main_inflow") is not None else None)
            for row in result.get("data", [])[:limit]
        ]
        return dict(result, data=rows, total_count=len(rows), is_stale=result.get("is_stale", False))

    market_sessions = staticmethod(sessions.sessions)
    world_market = staticmethod(global_board.world)
    stock_overview = staticmethod(stocks.stock_overview)
    market_heatmap = staticmethod(heatmap.heatmap)
    market_trends = staticmethod(trends.trends)
    world_news = staticmethod(headlines.headlines)
    market_overview = staticmethod(overview.get_market_overview)
    news = staticmethod(overview.get_flash_news)
    constituents = staticmethod(overview.get_sector_constituents)
    market_index = staticmethod(overview.get_market_index)
    gold = staticmethod(metals.get_gold_realtime)
    gold_history = staticmethod(metals.get_gold_history)
    trading_volume = staticmethod(volume.get_a_volume_7days)
    intraday = staticmethod(indices.get_indices_intraday)
