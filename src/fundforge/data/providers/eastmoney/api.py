"""Public eastmoney capabilities."""

from .equity import prices, statements
from .equity.prices import eastmoney_hk_bars, eastmoney_quote
from .equity.search import search
from .fund import catalog, research
from .fund import estimates as _estimates
from .fund.estimates import fundgz, trend_estimate
from .fund.funds import fund_api
from .fund.nav import akshare_nav, eastmoney_nav
from .fund.public import eastmoney_holdings, is_income, money_market, trading
from .fund.rankings import eastmoney_page
from .market_data import etf, indicators, market, news, pulse, sectors

ledger_estimate = _estimates.ledger_estimate

__all__ = [
    "akshare_nav",
    "catalog",
    "eastmoney_hk_bars",
    "eastmoney_holdings",
    "eastmoney_nav",
    "eastmoney_page",
    "eastmoney_quote",
    "etf",
    "fund_api",
    "fundgz",
    "indicators",
    "is_income",
    "ledger_estimate",
    "market",
    "money_market",
    "news",
    "prices",
    "pulse",
    "research",
    "search",
    "sectors",
    "statements",
    "trading",
    "trend_estimate",
]
