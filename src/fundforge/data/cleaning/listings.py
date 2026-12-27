"""Explicit exchange translations. Never guess a foreign listing from its bare symbol."""

from fundforge.data.cleaning.equity import hk_currency, market
from fundforge.data.cleaning.series import is_mainland


def listing(code):
    if is_mainland(code):
        return code[2:], {"sh": "SS", "sz": "SZ", "bj": "BJ"}[code[:2]]
    name, _, suffix = code.rpartition(".")
    return name, suffix


def listing_currency(code):
    if market(code) == "US":
        return "USD"
    if is_mainland(code):
        return "CNY"
    if code.endswith(".HK"):
        return hk_currency(code)
    # Do not infer currency for venues mixing major and minor units.
    return {
        "T": "JPY",
        "DE": "EUR",
        "PA": "EUR",
        "AS": "EUR",
        "MI": "EUR",
        "MC": "EUR",
        "NS": "INR",
        "TW": "TWD",
        "KS": "KRW",
        "SA": "BRL",
    }.get(listing(code)[1])
