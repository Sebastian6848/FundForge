from datetime import datetime
from zoneinfo import ZoneInfo

from fundforge.data.cleaning.funds import percent
from fundforge.data.cleaning.series import number, quote_time
from fundforge.data.providers.data_bridge.api import DataServiceError, bridge_estimate
from fundforge.data.providers.eastmoney.api import fundgz, ledger_estimate, trend_estimate
from fundforge.data.providers.sina.api import sina_estimate
from fundforge.data.providers.sse.api import calendar

__all__ = ["estimate", "fund_session", "fundgz", "ledger_quote", "resolve_quote", "trend_estimate"]


def estimate(fund_code):
    try:
        data = bridge_estimate(fund_code)
        if data and data.get("estimate_value") is not None:
            return data
    except (DataServiceError, OSError, ValueError, KeyError, TypeError, AttributeError):
        data = None
    try:
        alternative = sina_estimate(fund_code)
        if alternative and alternative["estimate_time"][:10] > alternative["net_worth_date"]:
            alternative.pop("source")
            return alternative
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return data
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
    if day == session and (number(result.get("net_worth")) or 0) > 0:
        return result
    has_estimate = stamp == session and (
        (number(result.get("estimate_value")) or 0) > 0 or percent(result.get("estimate_change")) is not None
    )
    try:
        other = sina_estimate(code)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        other = None
    if not other:
        return result or None
    other_day = (quote_time(other.get("net_worth_date")) or "")[:10]
    if (number(other.get("net_worth")) or 0) > 0 and day < other_day <= session:
        result.update(
            net_worth=other["net_worth"],
            net_worth_date=other_day,
            previous_nav=number(result.get("net_worth")) if day else None,
            nav_change=None,
            nav_source="sina",
        )
    if has_estimate or (quote_time(other.get("estimate_time")) or "")[:10] != session:
        return result or None
    for field in ("estimate_value", "estimate_time", "estimate_change"):
        result[field] = other.get(field)
    return dict(result, estimate_source="sina")


def resolve_quote(item, session):
    """Select one price and its matching daily change for every consumer."""
    nav = number(item.get("net_worth"))
    day = (quote_time(item.get("net_worth_date")) or "")[:10]
    if (nav or 0) <= 0 or not day or day > session:
        nav, day = None, ""
    stamp = quote_time(item.get("estimate_time")) or ""
    estimate = number(item.get("estimate_value"))
    change = percent(item.get("estimate_change"))
    if day != session and stamp[:10] == session:
        if (estimate or 0) <= 0 and nav and change is not None and change > -100:
            estimate = nav * (1 + change / 100)
        if (estimate or 0) > 0:
            if change is None and nav:
                change = (estimate / nav - 1) * 100
            return {
                "price": estimate,
                "stamp": stamp,
                "estimated": True,
                "change_pct": change,
                "net_worth": nav,
                "net_worth_date": day,
                "previous_nav": nav,
                "source": "新浪估算" if item.get("estimate_source") == "sina" else "天天基金估算",
            }
    if not nav:
        return None
    previous = number(item.get("previous_nav")) if day == session else None
    change = percent(item.get("nav_change")) if day == session else None
    if change is None and (previous or 0) > 0:
        change = (nav / previous - 1) * 100
    return {
        "price": nav,
        "stamp": day,
        "estimated": False,
        "change_pct": change,
        "net_worth": nav,
        "net_worth_date": day,
        "previous_nav": previous,
        "source": "新浪净值" if item.get("nav_source") == "sina" else "天天基金净值",
    }
