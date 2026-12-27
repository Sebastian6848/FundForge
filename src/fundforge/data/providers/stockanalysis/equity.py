import json
import re
from datetime import datetime

import requests
from bs4 import BeautifulSoup

from fundforge.data.cleaning.equity import (
    BALANCE,
    CASH,
    INCOME,
    dividend,
    mapped,
    market,
    statement,
)
from fundforge.data.cleaning.listings import listing
from fundforge.data.cleaning.series import number

EXCHANGES = {
    "SS": "SHA",
    "SZ": "SHE",
    "HK": "HKG",
    "T": "TYO",
    "DE": "ETR",
    "L": "LON",
    "PA": "EPA",
    "AS": "AMS",
    "TO": "TSX",
    "AX": "ASX",
    "NS": "NSE",
    "TW": "TPE",
    "KS": "KRX",
    "SW": "SWX",
    "MI": "BIT",
    "MC": "BME",
    "SI": "SGX",
    "SA": "BVMF",
}


def supports(code):
    return listing(code)[1] in EXCHANGES and not code.startswith("^")


def get(url, **params):
    response = requests.get(url, params=params, timeout=(3, 7))
    response.raise_for_status()
    return response


def sa_path(code):
    if market(code) == "US":
        return "s/" + code, "stocks/" + code.lower()
    name, suffix = listing(code)
    exchange = EXCHANGES[suffix]
    return f"a/{exchange}-{name}", f"quote/{exchange.lower()}/{name.lower()}"


def page(code, path, **params):
    key, slug = sa_path(code)
    body = get(f"https://stockanalysis.com/{slug}/{path}/", **params).content.decode("utf-8")
    if 'uid:"' + key[2:] + '"' not in body:
        raise ValueError("Stock Analysis listing mismatch")
    return body


def bars(code, adjust, start, end):
    key, _ = sa_path(code)
    rows = get("https://api.stockanalysis.com/api/symbol/" + key + "/history", range="5Y").json()["data"]
    if not rows or start and len(rows) > 1200 and min(r["t"] for r in rows) > start:
        return []
    result = []
    for row in rows:
        close = number(row.get("c"))
        if not close:
            continue
        ratio = 1
        if adjust == "qfq":
            adjusted = number(row.get("a"))
            if not adjusted:
                return []
            ratio = adjusted / close
        result.append(
            {
                "date": row["t"],
                "open": row["o"] * ratio,
                "high": row["h"] * ratio,
                "low": row["l"] * ratio,
                "close": close * ratio,
                "volume": row.get("v"),
            }
        )
    return result


def _date(raw):
    try:
        return datetime.strptime(raw, "%b %d, %Y").date()
    except ValueError:
        return None


def dividends(code):
    soup = BeautifulSoup(page(code, "dividend"), "html.parser")
    rows = []
    for tr in soup.select("table tr"):
        cells = [td.get_text(" ", strip=True) for td in tr.select("td")]
        if len(cells) != 4:
            continue
        if market(code) == "US" and cells[1].startswith("$"):
            cells[1] = cells[1][1:] + " USD"
        amount = re.fullmatch(r"([\d.,]+)\s+([A-Z]{3})", cells[1])
        if amount:
            rows.append(
                dividend(
                    _date(cells[0]), amount[1].replace(",", ""), amount[2], _date(cells[3]), _date(cells[2])
                )
            )
    return rows


NAMES = {
    INCOME: "revenue|cor|gp|opinc|pretax|taxexp|netinc|epsBasic|epsdil|ebitda|rnd",
    BALANCE: "assets|liabilities|totalCommonEquity|assetsc|currentLiabilities|cashneq|inventory|accountsReceivable|debtnc|debt",
    CASH: "ncfo|ncfi|ncff|capex|fcf|commonDividendCF|ncf",
}


def _array(body, key):
    match = re.search(r"(?:^|,)" + key + r":\[([^\[\]]*)\]", body)
    if not match:
        return []
    return [number(x) for x in match[1].split(",")]


def financials(code, period, sections):
    rows = []
    for section in sections:
        path = {INCOME: "income-statement", BALANCE: "balance-sheet", CASH: "cash-flow-statement"}[section]
        body = page(code, "financials/" + path, **({"p": period} if period == "quarterly" else {}))
        if 'period:"' + period + '"' not in body:
            raise ValueError("Stock Analysis reporting period mismatch")
        currency = re.search(r"Financials in (?:millions |billions |thousands )?([A-Z]{3})\b", body)
        # Embedded arrays already use base units. Only read scalar arrays; never run scripts.
        block = body.split("financialData:{", 1)[1].split("}", 1)[0]
        dates = json.JSONDecoder().raw_decode(block.split("datekey:", 1)[1])[0]
        arrays = {key: _array(block, key) for key in NAMES[section].split("|")}
        for i, stamp in enumerate(dates):
            if stamp == "TTM":
                continue
            raw = {k: v[i] for k, v in arrays.items() if len(v) == len(dates)}
            rows.append(
                statement(
                    section, stamp, currency[1] if currency else None, mapped(section, raw, NAMES[section])
                )
            )
    return rows
