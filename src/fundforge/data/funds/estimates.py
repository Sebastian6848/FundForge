from fundforge.data.providers.data_bridge.api import bridge_estimate
from fundforge.data.providers.eastmoney.api import fundgz as fundgz
from fundforge.data.providers.eastmoney.api import trend_estimate as trend_estimate
from fundforge.data.providers.sina.api import sina_estimate


def estimate(fund_code):
    try:
        data = bridge_estimate(fund_code)
        if data and data.get("estimate_value") is not None:
            return data
    except Exception:
        data = None
    try:
        alternative = sina_estimate(fund_code)
        if alternative and alternative["estimate_time"][:10] > alternative["net_worth_date"]:
            alternative.pop("source")
            return alternative
    except Exception:
        pass
    return data
