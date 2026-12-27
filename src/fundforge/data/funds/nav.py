"""Unit NAV adapters. Never substitute exchange prices or accumulated NAV."""

from fundforge.data.cleaning.nav import with_cumulative as with_cumulative
from fundforge.data.providers.data_bridge.api import bridge_nav as bridge_nav
from fundforge.data.providers.eastmoney.api import akshare_nav as akshare_nav
from fundforge.data.providers.eastmoney.api import eastmoney_nav as eastmoney_nav
from fundforge.data.providers.ths.api import ths_nav as ths_nav
from fundforge.data.providers.tushare.api import tushare_nav as tushare_nav
