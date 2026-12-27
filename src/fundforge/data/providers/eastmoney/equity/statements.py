import re
from decimal import Decimal

import requests
from bs4 import BeautifulSoup

from fundforge.data.cleaning.equity import (
    BALANCE,
    CASH,
    INCOME,
    date_text,
    dividend,
    hk_currency,
    mapped,
    statement,
)

EM = {
    INCOME: "TOTAL_OPERATE_INCOME|OPERATE_COST||OPERATE_PROFIT|TOTAL_PROFIT|INCOME_TAX|PARENT_NETPROFIT|BASIC_EPS|DILUTED_EPS||RESEARCH_EXPENSE",
    BALANCE: "TOTAL_ASSETS|TOTAL_LIABILITIES|TOTAL_PARENT_EQUITY|TOTAL_CURRENT_ASSETS|TOTAL_CURRENT_LIAB|MONETARYFUNDS|INVENTORY|ACCOUNTS_RECE|LONG_LOAN|",
    CASH: "NETCASH_OPERATE|NETCASH_INVEST|NETCASH_FINANCE|CONSTRUCT_LONG_ASSET|||CCE_ADD",
}
HK = {
    INCOME: "营业额||毛利|经营溢利|除税前溢利|税项|股东应占溢利|每股基本盈利|每股摊薄盈利||",
    BALANCE: "总资产|总负债|股东权益|流动资产合计|流动负债合计|现金及等价物|存货|应收帐款|长期贷款|",
    CASH: "经营业务现金净额|投资业务现金净额|融资业务现金净额|||已付股息(融资)|现金净额",
}
TITLES = {INCOME: "利润表", BALANCE: "资产负债表", CASH: "现金流量表"}


def hk_profile(code):
    import akshare as ak

    r = ak.stock_hk_company_profile_em(symbol=code[:-3].zfill(5)).iloc[0]
    return {
        "name": r["公司名称"],
        "industry": r["所属行业"],
        "exchange": "HKEX",
        "currency": hk_currency(code),
        "domicile": r["注册地"],
        "website": r["公司网址"],
        "description": r["公司介绍"],
        "employees": r["员工人数"],
        "founded": date_text(r["公司成立日期"]),
    }


def mainland_statements(code, period, sections, limit):
    base = "https://emweb.securities.eastmoney.com/PC_HSF10/NewFinanceAnalysis/"

    def fetch(path, **params):
        response = requests.get(base + path, params=params, timeout=(2, 6))
        response.raise_for_status()
        return response

    page = BeautifulSoup(fetch("Index", type="web", code=code).content, "html.parser")
    params = {
        "companyType": page.select_one("#hidctype")["value"],
        "code": code.upper(),
        "reportDateType": "0",
    }
    dates = fetch("zcfzbDateAjaxNew", **params).json()["data"]
    stamps = [date_text(r["REPORT_DATE"]) for r in dates]
    stamps = sorted({d for d in stamps if d and (period != "annual" or d.endswith("-12-31"))}, reverse=True)[
        :limit
    ]
    rows = []
    for section in sections:
        path = {INCOME: "lrb", BALANCE: "zcfzb", CASH: "xjllb"}[section] + "AjaxNew"
        single = period == "quarterly" and section != BALANCE
        for offset in range(0, len(stamps), 5):
            batch = stamps[offset : offset + 5]
            data = fetch(path, **params, reportType="2" if single else "1", dates=",".join(batch)).json()
            for r in data.get("data") or []:
                stamp = date_text(r.get("REPORT_DATE"))
                if r.get("SECURITY_CODE") != code[2:] or stamp not in batch:
                    continue
                if single and not str(r.get("REPORT_TYPE")).endswith("季度"):
                    continue
                rows.append(
                    statement(
                        section,
                        stamp,
                        r.get("CURRENCY"),
                        mapped(section, r, EM[section]),
                        r.get("NOTICE_DATE"),
                    )
                )
    return rows


def hk_statements(code, period, sections):
    import akshare as ak

    digits = code[:-3].zfill(5)
    response = requests.get(
        "https://datacenter.eastmoney.com/securities/api/data/v1/get",
        params={
            "reportName": "RPT_CUSTOM_HKSK_APPFN_CASHFLOW_SUMMARY",
            "columns": "SECUCODE,SECURITY_CODE,SECURITY_NAME_ABBR,START_DATE,REPORT_DATE,FISCAL_YEAR,CURRENCY,ACCOUNT_STANDARD,REPORT_TYPE",
            "filter": f'(SECUCODE="{digits}.HK")',
            "source": "F10",
            "client": "PC",
        },
        timeout=(3, 7),
    )
    response.raise_for_status()
    reports = response.json()["result"]["data"][0]["REPORT_LIST"]
    currencies = {"人民币": "CNY", "港元": "HKD", "港币": "HKD", "美元": "USD", "欧元": "EUR"}
    by_date = {
        date_text(r["REPORT_DATE"]): currencies.get(r["CURRENCY"], r["CURRENCY"])
        for r in reports
        if r.get("SECURITY_CODE") == digits and (period != "annual" or r["REPORT_TYPE"] == "年报")
    }
    rows = []
    for section in sections:
        frame = ak.stock_financial_hk_report_em(
            symbol=digits, indicator=TITLES[section], period="年度" if period == "annual" else "报告期"
        )
        grouped = {}
        for r in frame.to_dict("records"):
            stamp = date_text(r["报告期"])
            if stamp in by_date and r["股票代码"] == digits:
                grouped.setdefault(stamp, {})[r["项目名称"]] = r["金额"]
        for stamp, items in grouped.items():
            rows.append(statement(section, stamp, by_date[stamp], mapped(section, items, HK[section])))
    return rows


def hk_dividends(code):
    import akshare as ak

    frame = ak.stock_hk_dividend_payout_em(symbol=code[:-3].zfill(5))
    rows = []
    currencies = {"港币": "HKD", "港元": "HKD", "人民币": "CNY", "美元": "USD", "港仙": "HKD", "美分": "USD"}
    for r in frame.to_dict("records"):
        plan = str(r.get("分红方案")).replace(" ", "")
        match = re.fullmatch(r"每股(?:派)?(港币|人民币|美元)?([0-9.]+)(港元|美元|港仙|美分|元|人民币)", plan)
        if not match:
            continue
        currency = currencies.get(match[1] or match[3])
        if not currency:
            continue
        amount = Decimal(match[2]) / (100 if match[3] in ("港仙", "美分") else 1)
        rows.append(
            dividend(
                r.get("除净日"),
                amount,
                currency,
                r.get("发放日"),
                declared=r.get("最新公告日期"),
            )
        )
    return rows
