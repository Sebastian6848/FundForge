"""Public data center reports. Fetch a bounded window in descending report order."""

import json
import re
from urllib.parse import urlencode

from fundforge.data.cache.http import get
from fundforge.data.cleaning.series import day, number

MACRO = {
    "cpi": ("RPT_ECONOMY_CPI", "REPORT_DATE", {"CPI 同比": "NATIONAL_SAME"}),
    "ppi": ("RPT_ECONOMY_PPI", "REPORT_DATE", {"PPI 同比": "BASE_SAME"}),
    "pmi": (
        "RPT_ECONOMY_PMI",
        "REPORT_DATE",
        {"制造业 PMI": "MAKE_INDEX", "非制造业商务活动": "NMAKE_INDEX"},
    ),
    "lpr": ("RPTA_WEB_RATE", "TRADE_DATE", {"1 年期 LPR": "LPR1Y", "5 年期以上 LPR": "LPR5Y"}),
    "yield": (
        "RPTA_WEB_TREASURYYIELD",
        "SOLAR_DATE",
        {"2 年": "EMM00588704", "5 年": "EMM00166462", "10 年": "EMM00166466", "30 年": "EMM00166469"},
    ),
}
EQUITY = {
    "pledge": ("RPT_CSDC_LIST", "TRADE_DATE", {"质押比例": "PLEDGE_RATIO"}),
    "value": (
        "RPT_VALUEANALYSIS_DET",
        "TRADE_DATE",
        {"PE (TTM)": "PE_TTM", "PB (MRQ)": "PB_MRQ", "PS (TTM)": "PS_TTM", "市现率 (TTM)": "PCF_OCF_TTM"},
    ),
    "holders": ("RPT_HOLDERNUM_DET", "END_DATE", {"股东户数": "HOLDER_NUM"}),
    "margin": ("RPTA_WEB_RZRQ_GGMX", "DATE", {"融资余额": "RZYE", "融券余额": "RQYE", "融资净买入": "RZJME"}),
    "quality": (
        "RPT_F10_FINANCE_MAINFINADATA",
        "REPORT_DATE",
        {"ROIC": "ROIC", "加权 ROE": "ROEJQ", "销售净利率": "XSJLL"},
    ),
    "dupont": (
        "RPT_F10_FINANCE_MAINFINADATA",
        "REPORT_DATE",
        {"总资产周转率（次）": "TOAZZL", "权益乘数（倍）": "QYCS"},
    ),
    "cash": (
        "RPT_F10_FINANCE_MAINFINADATA",
        "REPORT_DATE",
        {
            "经营现金净额": "NETCASH_OPERATE_PK",
            "归母净利润": "PARENTNETPROFIT",
            "扣非归母净利润": "KCFJCXSYJLR",
        },
    ),
}
EVENTS = {
    "block": ("RPT_DATA_BLOCKTRADE", "TRADE_DATE", "DEAL_AMT", "BUYER_NAME", "SELLER_NAME"),
    "bill": ("RPT_DAILYBILLBOARD_DETAILSNEW", "TRADE_DATE", "BILLBOARD_NET_AMT", "EXPLANATION", None),
    "unlock": ("RPT_LIFT_STAGE", "FREE_DATE", "CURRENT_FREE_SHARES", "FREE_SHARES_TYPE", None),
    "changes": ("RPT_SHARE_HOLDER_INCREASE", "NOTICE_DATE", "CHANGE_NUM", "HOLDER_NAME", "DIRECTION"),
}


def _rows(report, field, code, limit):
    params = {
        "reportName": report,
        "columns": "ALL",
        "pageSize": limit,
        "sortColumns": field,
        "sortTypes": -1,
        "source": "WEB",
        "client": "WEB",
    }
    identity = "SCODE" if report == "RPTA_WEB_RZRQ_GGMX" else "SECURITY_CODE"
    if identity == "SCODE":
        params["columns"] = "SCODE,DATE,RZYE,RQYE,RZJME,RZMRE,RZCHE,RZRQYE"
        params["pageSize"] = min(limit, 500)
    if code:
        if not re.fullmatch("[0-9]{6}", code):
            raise ValueError("Invalid code")
        params["filter"] = f'({identity}="{code}")'
    data = json.loads(
        get("https://datacenter-web.eastmoney.com/api/data/v1/get?" + urlencode(params), ttl=1800)
    )
    if not data.get("success"):
        if data.get("code") == 9201:
            return []
        raise ValueError("Report unavailable")
    rows = data["result"]["data"]
    if code and any(row[identity] != code for row in rows):
        raise ValueError("Wrong security")
    return rows


def observations(group, code=""):
    report, field, columns = (EQUITY if code else MACRO)[group]
    output = {label: {} for label in columns}
    for row in _rows(
        report, field, code, 750 if group in ("yield", "value", "margin") else 50 if code else 120
    ):
        period = day(row[field])
        if field == "REPORT_DATE" and not code:
            period = period[:7]
        if report == "RPT_F10_FINANCE_MAINFINADATA" and (
            not period.endswith("12-31") or row.get("CURRENCY") != "CNY"
        ):
            continue
        if group == "margin":
            for total, left, right in (("RZRQYE", "RZYE", "RQYE"), ("RZMRE", "RZCHE", "RZJME")):
                a, b, c = (number(row.get(key)) for key in (total, left, right))
                if None not in (a, b, c) and abs(a - b - c) > 0.01:
                    raise ValueError("Inconsistent margin amounts")
        for label, column in columns.items():
            value = number(row.get(column))
            if value is not None:
                output[label][period] = value / 1e8 if group in ("cash", "margin") else value
    return output


EVENT_NUMBERS = {
    "changes": {
        "average_price": "TRADE_AVERAGE_PRICE",
        "change_pct": "AFTER_CHANGE_RATE",
        "holding": "AFTER_HOLDER_NUM",
        "holding_pct": "HOLD_RATIO",
    },
    "unlock": {
        "holders": "BATCH_HOLDER_NUM",
        "before20": "B20_ADJCHRATE",
        "after20": "A20_ADJCHRATE",
    },
    "bill": {
        "buy": "BILLBOARD_BUY_AMT",
        "sell": "BILLBOARD_SELL_AMT",
        "after1": "D1_CLOSE_ADJCHRATE",
        "after5": "D5_CLOSE_ADJCHRATE",
        "after10": "D10_CLOSE_ADJCHRATE",
    },
    "block": {
        "price": "DEAL_PRICE",
        "volume": "DEAL_VOLUME",
        "after1": "CHANGE_RATE_1DAYS",
        "after5": "CHANGE_RATE_5DAYS",
        "after10": "CHANGE_RATE_10DAYS",
    },
}


def _scaled(row, key, factor):
    value = number(row.get(key))
    return None if value is None else value * factor


def _event_fields(group, row):
    fields = {key: number(row.get(name)) for key, name in EVENT_NUMBERS[group].items()}
    if group == "changes":
        fields["method"] = row.get("MARKET") or None
        for key, name in (("start", "START_DATE"), ("end", "END_DATE")):
            try:
                fields[key] = day(row.get(name))
            except ValueError:
                fields[key] = None
    elif group == "unlock":
        fields.update(
            market_cap=_scaled(row, "LIFT_MARKET_CAP", 10000),
            total_pct=_scaled(row, "TOTAL_RATIO", 100),
            float_pct=_scaled(row, "FREE_RATIO", 100),
        )
    elif group == "block":
        fields["premium"] = _scaled(row, "PREMIUM_RATIO", 100)
    return fields


def events(group, code):
    report, field, column, first, second = EVENTS[group]
    return [
        {
            "date": day(row[field]),
            "value": number(row.get(column)),
            "detail": row.get(first),
            "extra": row.get(second),
            **_event_fields(group, row),
        }
        for row in _rows(report, field, code, 50)
    ]
