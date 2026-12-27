"""Public fund endpoints. Only decode data, never execute downloaded JavaScript."""

import json

from fundforge.data.cache.http import get
from fundforge.data.cleaning.funds import percent, portfolio, stock_market
from fundforge.data.cleaning.series import day, number

NAV_URL = "https://api.fund.eastmoney.com/f10/lsjz"


def eastmoney_holdings(code):
    url = "https://fundmobapi.eastmoney.com/FundMNewApi/FundMNInverstPosition"
    raw = json.loads(get(f"{url}?FCODE={code}&deviceid=Wap&plat=WAP&product=EFund&version=2.0.0", ttl=3600))
    data = raw["Datas"]
    stocks = [
        dict(
            code=r["GPDM"],
            name=r.get("GPJC"),
            ratio=percent(r.get("JZBL")),
            market=stock_market(r["GPDM"]),
            industry=r.get("INDEXNAME"),
            change_pct_points=percent(r.get("PCTNVCHG")),
        )
        for r in data.get("fundStocks") or []
        if r.get("GPDM")
    ]
    bonds = [
        dict(code=r["ZQDM"], name=r.get("ZQMC"), ratio=percent(r.get("ZJZBL")))
        for r in data.get("fundboods") or data.get("fundBonds") or []
        if r.get("ZQDM")
    ]
    funds = [
        dict(code=r["TZJJDM"], name=r.get("TZJJMC"), ratio=percent(r.get("ZJZBL")))
        for r in data.get("fundfofs") or []
        if r.get("TZJJDM")
    ]
    return portfolio(stocks, bonds, funds, day(raw["Expansion"]), "eastmoney")


def is_income(data):
    return data.get("FundType") == "005" or "万份" in str(data.get("SYType"))


def money_market(code):
    url = f"{NAV_URL}?fundCode={code}&pageIndex=1&pageSize=90"
    data = json.loads(get(url, referer="https://fundf10.eastmoney.com/"))["Data"]
    if not is_income(data):
        return {}
    rows = data.get("LSJZList") or []
    return {
        key: sorted(
            [
                dict(date=day(row["FSRQ"]), value=number(row.get(field)))
                for row in rows
                if number(row.get(field)) is not None
            ],
            key=lambda r: r["date"],
        )
        for key, field in (("income_per_10k", "DWJZ"), ("annualized_7d_pct", "LJJZ"))
    }


def trading(code):
    url = f"{NAV_URL}?fundCode={code}&pageIndex=1&pageSize=1"
    payload = json.loads(get(url, referer="https://fundf10.eastmoney.com/"))["Data"]
    row = payload["LSJZList"][0]
    return dict(
        code=code,
        navDate=day(row["FSRQ"]),
        purchase=row.get("SGZT"),
        redemption=row.get("SHZT"),
        daily_return=None if is_income(payload) else percent(row.get("JZZZL")),
    )
