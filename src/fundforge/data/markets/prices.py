"""Prices in listing currency, volumes in shares. No FX conversion."""

from fundforge.data.providers.baostock.api import bao_bars as bao_bars
from fundforge.data.providers.eastmoney.api import eastmoney_hk_bars as eastmoney_hk_bars
from fundforge.data.providers.eastmoney.api import eastmoney_quote as eastmoney_quote
from fundforge.data.providers.eastmoney.api import prices as eastmoney_prices
from fundforge.data.providers.sina.api import overseas_sina_quote as overseas_sina_quote
from fundforge.data.providers.sina.api import sina_bars as sina_bars
from fundforge.data.providers.sina.api import sina_quote as sina_quote
from fundforge.data.providers.tencent.api import hk_bars as hk_bars
from fundforge.data.providers.tencent.api import hk_quote as hk_quote
from fundforge.data.providers.tencent.api import prices as tencent_prices
from fundforge.data.providers.tencent.api import tencent_quote as tencent_quote
from fundforge.data.providers.tencent.api import us_bars as us_bars
from fundforge.data.providers.tencent.api import us_quote as us_quote
from fundforge.data.providers.yahoo.api import yahoo_bars as yahoo_bars
from fundforge.data.providers.yahoo.api import yahoo_quote as yahoo_quote
from fundforge.data.providers.yahoo.api import yahoo_symbol as yahoo_symbol


def mainland_bars(source, *args):
    provider = tencent_prices if source == "tencent" else eastmoney_prices
    return provider.mainland_bars(*args)
