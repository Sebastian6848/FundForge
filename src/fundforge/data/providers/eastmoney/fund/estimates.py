from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import requests

from fundforge.data.cleaning.series import number, series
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


def ledger_estimate(code):
    """The legacy JSONP feed may be unavailable. Keep NAV separate from estimates."""
    try:
        result = fundgz(code)
        if result and (number(result.get("estimate_value")) or 0) > 0 and result.get("estimate_time"):
            return result
    except (ValueError, requests.RequestException):
        result = None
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
                if "货币" in (item.get("SHORTNAME") or "") or item.get("NAVCHGRT") == "--":
                    return None
                return {
                    "name": item.get("SHORTNAME"),
                    "net_worth": item.get("NAV"),
                    "net_worth_date": item.get("PDATE"),
                    "estimate_value": item.get("GSZ"),
                    "estimate_change": item.get("GSZZL"),
                    "estimate_time": item.get("GZTIME"),
                }
    except (ValueError, requests.RequestException):
        pass
    if result and (number(result.get("net_worth")) or 0) > 0:
        return result
    today = datetime.now(ZoneInfo("Asia/Shanghai")).date()
    rows = eastmoney_nav(code, (today - timedelta(days=30)).isoformat(), today.isoformat())
    valid = [r for r in rows if (number(r["nav"]) or 0) > 0 and r["date"] <= today.isoformat()]
    if valid:
        latest = max(valid, key=lambda r: r["date"])
        return {"net_worth": latest["nav"], "net_worth_date": latest["date"]}
