"""Shared adapter primitives. Amounts in units of the reported currency, never thousands."""

import re
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from fundforge.data.cleaning.series import day, is_mainland, number

INCOME = "income"
BALANCE = "balance_sheet"
CASH = "cash_flow"
SECTIONS = (INCOME, BALANCE, CASH)
FIELDS = {
    INCOME: (
        "revenue",
        "cost_of_revenue",
        "gross_profit",
        "operating_income",
        "pretax_income",
        "income_tax",
        "net_income",
        "basic_eps",
        "diluted_eps",
        "ebitda",
        "research_and_development",
    ),
    BALANCE: (
        "total_assets",
        "total_liabilities",
        "equity",
        "current_assets",
        "current_liabilities",
        "cash",
        "inventory",
        "receivables",
        "long_term_debt",
        "total_debt",
    ),
    CASH: (
        "operating_cash_flow",
        "investing_cash_flow",
        "financing_cash_flow",
        "capital_expenditure",
        "free_cash_flow",
        "dividends_paid",
        "net_cash_change",
    ),
}


def hk_currency(code):
    """Hong Kong RMB counters use five-digit 8xxxx codes, distinct from e.g. 8000.HK."""
    return "CNY" if re.fullmatch(r"8[0-9]{4}\.HK", code) else "HKD"


def market(code):
    if is_mainland(code):
        return "CN"
    if code.endswith(".HK"):
        return "HK"
    if re.fullmatch("[A-Z]{1,6}(-[A-Z])?", code):
        return "US"
    return "GLOBAL"


def date_text(value):
    try:
        return day(value)
    except ValueError:
        return None


def local_time(timestamp, zone):
    if number(timestamp):
        return datetime.fromtimestamp(float(timestamp), UTC).astimezone(ZoneInfo(zone)).isoformat()


def mapped(section, row, fields):
    """Order is defined once in FIELDS. Empty names denote unavailable items."""
    return {
        key: number(row.get(name))
        for key, name in zip(FIELDS[section], fields.split("|"), strict=True)
        if name
    }


def statement(section, stamp, currency, values, reported=None):
    return {
        "section": section,
        "date": date_text(stamp),
        "currency": currency,
        "values": values,
        "reported_at": date_text(reported),
    }


def dividend(ex_date, cash, currency, payment=None, record=None, declared=None):
    return {
        "ex_date": date_text(ex_date),
        "cash_per_share": number(cash),
        "currency": currency,
        "payment_date": date_text(payment),
        "record_date": date_text(record),
        "declaration_date": date_text(declared),
    }
