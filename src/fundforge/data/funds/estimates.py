from datetime import datetime
from zoneinfo import ZoneInfo

from fundforge.data.cleaning.funds import percent
from fundforge.data.cleaning.series import number, quote_time
from fundforge.data.providers.data_bridge.api import bridge_estimate
from fundforge.data.providers.eastmoney.api import fundgz as fundgz
from fundforge.data.providers.eastmoney.api import ledger_estimate
from fundforge.data.providers.eastmoney.api import trend_estimate as trend_estimate
from fundforge.data.providers.sina.api import sina_estimate
from fundforge.data.providers.sse.api import calendar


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


def fund_session():
    today = datetime.now(ZoneInfo("Asia/Shanghai")).date()
    try:
        return calendar().date_to_session(today, direction="previous").date().isoformat()
    except ValueError:
        return today.isoformat()


def ledger_quote(code):
    """Keep published figures together and only supplement missing session estimates."""
    result = ledger_estimate(code) or {}
    if result.get("income"):
        return None
    session = fund_session()
    day = (quote_time(result.get("net_worth_date")) or "")[:10]
    stamp = (quote_time(result.get("estimate_time")) or "")[:10]
    if (
        day == session
        and (number(result.get("net_worth")) or 0) > 0
        and percent(result.get("nav_change")) is not None
    ):
        return result
    if stamp == session and (
        (number(result.get("estimate_value")) or 0) > 0 or percent(result.get("estimate_change")) is not None
    ):
        return result
    try:
        other = sina_estimate(code)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        other = None
    if not other or (quote_time(other.get("estimate_time")) or "")[:10] != session:
        return result or None
    if (number(other.get("net_worth")) or 0) > 0 and other.get("net_worth_date", "") > day:
        result.update(
            net_worth=other["net_worth"],
            net_worth_date=other["net_worth_date"],
            nav_change=None,
            nav_source="sina",
        )
    for field in ("estimate_value", "estimate_time", "estimate_change"):
        result[field] = other.get(field)
    return dict(result, estimate_source="sina")
