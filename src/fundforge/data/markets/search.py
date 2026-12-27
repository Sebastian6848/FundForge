"""Stock suggestions. Local-language names and international listings are complementary."""

import logging
import re
from concurrent.futures import ThreadPoolExecutor

from fundforge.core.errors import ServiceError
from fundforge.data.cleaning.equity import market
from fundforge.data.cleaning.series import symbol
from fundforge.data.cleaning.symbols import listed_board
from fundforge.data.providers.eastmoney.api import search as eastmoney
from fundforge.data.providers.tencent.api import search as tencent
from fundforge.data.providers.yahoo.api import search as yahoo

_pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="stock-search")


def _items(fetch, term, source):
    results = []
    for raw, name, expected, exchange in fetch(term):
        if not raw or not isinstance(name, str) or not name.strip():
            continue
        try:
            code = symbol(raw.replace(".", "-") if expected == "US" else raw)
        except ServiceError:
            continue
        region = market(code)
        if expected and expected != region:
            continue
        if region == "CN":
            exchange = {"sh": "上交所", "sz": "深交所", "bj": "北交所"}[code[:2]]
        if region == "HK":
            exchange = "港交所"
        results.append(
            {"symbol": code, "name": name.strip(), "market": region, "exchange": exchange, "source": source}
        )
        if board := listed_board(code):
            results[-1]["board"] = board
    return results


def lookup(term):
    exact_cn = None
    if re.fullmatch(r"(?:sh|sz|bj)?[0-9]{6}(?:[.](?:sh|ss|sz|bj))?", term, re.I):
        exact_cn = symbol(term)
        term = exact_cn[2:]
    # Run both searches for Latin names, where ADRs and local listings can share a name.
    global_job = _pool.submit(_items, yahoo, term, "yfinance") if term.isascii() and not exact_cn else None
    rows = []
    for key, fetch in (("eastmoney", eastmoney), ("tencent", tencent)):
        try:
            rows = _items(fetch, term, key)
            if exact_cn:
                rows = [row for row in rows if row["symbol"] == exact_cn]
        except Exception as exc:  # noqa: BLE001 - isolate providers
            logging.getLogger(__name__).debug("Stock search failed on %s (%s)", key, type(exc).__name__)
            continue
        if rows:
            break
    if exact_cn and rows:
        return rows[:1]
    if not rows and global_job is None:
        global_job = _pool.submit(_items, yahoo, term, "yfinance")
    if global_job:
        try:
            rows.extend(global_job.result())
        except Exception as exc:  # noqa: BLE001 - retain local matches
            logging.getLogger(__name__).debug("Yahoo search failed (%s)", type(exc).__name__)
    unique = {}
    for row in rows:
        if not exact_cn or row["symbol"] == exact_cn:
            unique.setdefault(row["symbol"], row)

    def rank(row):
        code = row["symbol"]
        bare = code[2:] if row["market"] == "CN" else code.removesuffix(".HK")
        name = row["name"].upper()
        exact = term.upper() in (code.upper(), bare, name) or (
            row["market"] == "HK" and term == bare.zfill(5)
        )
        return not exact, not name.startswith(term.upper()), len(name) if name.startswith(term.upper()) else 0

    return sorted(unique.values(), key=rank)
