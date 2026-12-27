import requests

from fundforge.data.providers.eastmoney.fund.public import NAV_URL, is_income


def eastmoney_nav(code, start, end):
    rows = []
    for page in range(1, 11):
        response = requests.get(
            NAV_URL,
            headers={"Referer": "https://fundf10.eastmoney.com/"},
            params=dict(fundCode=code, startDate=start, endDate=end, pageIndex=page, pageSize=100),
            timeout=6,
        )
        response.raise_for_status()
        payload = response.json()
        if is_income(payload.get("Data") or {}):
            return []
        batch = (payload.get("Data") or {}).get("LSJZList")
        if not batch:
            break
        rows.extend(
            dict(
                date=r["FSRQ"],
                nav=r["DWJZ"],
                cumulative_nav=r.get("LJJZ"),
                dailyReturn=r.get("JZZZL"),
                dividend=r.get("FHFCZ"),
            )
            for r in batch
        )
        if len(rows) >= int(payload["TotalCount"]):
            return rows
    return []


def akshare_nav(code):
    import akshare as ak

    return (
        ak.fund_open_fund_info_em(symbol=code, indicator="单位净值走势")
        .rename(columns={"净值日期": "date", "单位净值": "nav", "日增长率": "dailyReturn"})
        .to_dict("records")
    )
