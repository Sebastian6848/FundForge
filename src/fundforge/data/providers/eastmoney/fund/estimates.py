from fundforge.data.cleaning.series import series
from fundforge.data.providers.eastmoney.fund.funds import fetch_estimate, fund_api


def direct_estimate(raw):
    return dict(
        name=raw.get("name") or raw.get("fS_name"),
        net_worth=raw.get("dwjz"),
        net_worth_date=raw.get("jzrq"),
        estimate_value=raw.get("gsz"),
        estimate_change=raw.get("gszzl"),
        estimate_time=raw.get("gztime"),
    )


def trend_estimate(code):
    raw = fund_api._fetch_raw_data(code)
    if raw:
        trend = fund_api.cleaner.clean_array_data(raw.get("Data_netWorthTrend"), "net_worth")
        return dict(direct_estimate(raw), trend=series(trend, nav=True))


def fundgz(fund_code):
    raw = fetch_estimate(fund_code, headers=fund_api.headers, timeout=1.5)
    return direct_estimate(raw) if raw else None
