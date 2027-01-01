from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import requests

from fundforge.data.cleaning.funds import percent
from fundforge.data.cleaning.series import number, quote_time, series
from fundforge.data.providers.eastmoney.fund.funds import fetch_estimate, fund_api

from .nav import eastmoney_nav


def direct_estimate(raw):
    return {
        "name": raw.get("name") or raw.get("fS_name"),
        "net_worth": raw.get("dwjz"),
        "net_worth_date": raw.get("jzrq"),
        "estimate_value": raw.get("gsz"),
        "estimate_change": raw.get("gszzl"),
        "estimate_time": raw.get("gztime"),
    }


def trend_estimate(code):
    raw = fund_api._fetch_raw_data(code)
    if raw:
        trend = fund_api.cleaner.clean_array_data(raw.get("Data_netWorthTrend"), "net_worth")
        return dict(direct_estimate(raw), trend=series(trend, nav=True))


def fundgz(fund_code):
    raw = fetch_estimate(fund_code, headers=fund_api.headers, timeout=1.5)
    return direct_estimate(raw) if raw and raw.get("fundcode", fund_code) == fund_code else None


def _mobile_quote(code):
    try:
        response = requests.get(
            "https://fundmobapi.eastmoney.com/FundMNewApi/FundMNFInfo",
            headers={**fund_api.headers, "Referer": "https://fund.eastmoney.com/"},
            params={"Fcodes": code, "deviceid": "Wap", "plat": "WAP", "product": "EFund", "version": "2.0.0"},
            timeout=3,
        )
        response.raise_for_status()
        for item in response.json().get("Datas") or []:
            if item.get("FCODE") == code and (item.get("NAV") or item.get("GSZ")):
                # Income products can put earnings per 10,000 units in NAV.
                if "货币" in (item.get("SHORTNAME") or "") or (
                    item.get("NAVCHGRT") == "--" and not quote_time(item.get("GZTIME"))
                ):
                    return {"income": True}
                return {
                    "name": item.get("SHORTNAME"),
                    "net_worth": item.get("NAV"),
                    "net_worth_date": item.get("PDATE"),
                    "nav_change": percent(item.get("NAVCHGRT")),
                    "estimate_value": item.get("GSZ"),
                    "estimate_change": item.get("GSZZL"),
                    "estimate_time": item.get("GZTIME"),
                }
    except (ValueError, requests.RequestException):
        pass


def ledger_estimate(code):
    """Check published NAV even when JSONP still carries an intraday estimate."""
    today = datetime.now(ZoneInfo("Asia/Shanghai")).date()
    mobile = _mobile_quote(code) or {}
    if mobile.get("income"):
        return mobile
    result = dict(mobile)
    if (
        mobile.get("net_worth_date") == today.isoformat()
        and mobile.get("nav_change") is not None
        and (number(mobile.get("net_worth")) or 0) > 0
    ):
        direct = {}
    else:
        try:
            direct = fundgz(code) or {}
        except (ValueError, requests.RequestException):
            direct = {}
    for value, stamp, change in (
        ("net_worth", "net_worth_date", "nav_change"),
        ("estimate_value", "estimate_time", "estimate_change"),
    ):
        incoming = quote_time(direct.get(stamp))
        current = quote_time(result.get(stamp))
        if incoming and incoming == current and value == "estimate_value" and percent(result.get(change)) is None:
            result[change] = direct.get(change)
        if incoming and (number(direct.get(value)) or 0) > 0 and (
            not current or incoming > current or (number(result.get(value)) or 0) <= 0
        ):
            result.update({key: direct.get(key) for key in (value, stamp, change)})
            result["name"] = direct.get("name") or result.get("name")

    try:
        rows = eastmoney_nav(code, (today - timedelta(days=30)).isoformat(), today.isoformat())
    except (ValueError, KeyError, TypeError, AttributeError, requests.RequestException):
        rows = []
    valid = sorted(
        (r for r in rows if (number(r["nav"]) or 0) > 0 and r["date"] <= today.isoformat()),
        key=lambda row: row["date"],
    )
    if valid:
        latest = valid[-1]
        day = (quote_time(result.get("net_worth_date")) or "")[:10]
        if latest["date"] > day or (number(result.get("net_worth")) or 0) <= 0:
            result.update(net_worth=latest["nav"], net_worth_date=latest["date"],
                          nav_change=percent(latest.get("dailyReturn")))
        elif latest["date"] == day and result.get("nav_change") is None:
            result["nav_change"] = percent(latest.get("dailyReturn"))
        previous = next((r for r in reversed(valid) if r["date"] < result["net_worth_date"]), None)
        if previous:
            result["previous_nav"] = number(previous["nav"])
            if result.get("nav_change") is None:
                result["nav_change"] = (number(result["net_worth"]) / result["previous_nav"] - 1) * 100
    return result or None
