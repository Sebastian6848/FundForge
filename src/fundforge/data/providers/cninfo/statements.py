from decimal import Decimal

from fundforge.data.cleaning.equity import date_text, dividend
from fundforge.data.cleaning.series import number
from fundforge.data.providers.akshare.runtime import run_js_provider


def cn_profile(code):
    import akshare as ak

    r = run_js_provider(ak.stock_profile_cninfo, symbol=code[2:]).iloc[0]
    if r["A股代码"] != code[2:]:
        return None
    return {
        "name": r["公司名称"],
        "industry": r["所属行业"],
        "exchange": r["所属市场"],
        "country": "中国",
        "currency": "CNY",
        "website": r["官方网站"],
        "description": r["主营业务"] or r["机构简介"],
        "listed_on": date_text(r["上市日期"]),
        "founded": date_text(r["成立日期"]),
    }


def cn_dividends(code):
    import akshare as ak

    frame = run_js_provider(ak.stock_dividend_cninfo, symbol=code[2:])
    rows = []
    for r in frame.to_dict("records"):
        amount = number(r.get("派息比例"))
        if amount and amount > 0:
            rows.append(
                dividend(
                    r.get("除权日"),
                    Decimal(str(amount)) / 10,
                    "CNY",
                    r.get("派息日"),
                    r.get("股权登记日"),
                    r.get("实施方案公告日期"),
                )
            )
    return rows
