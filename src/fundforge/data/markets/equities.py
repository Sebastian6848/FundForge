"""Cross-market stock research. A result never mixes statement periods from different providers."""

import os
import re
from concurrent.futures import ThreadPoolExecutor

from fundforge.data.cleaning.equity import FIELDS, SECTIONS, date_text, market
from fundforge.data.cleaning.series import bounds, invalid, number, quote_time, symbol
from fundforge.data.markets import prices, search
from fundforge.data.providers.cninfo.api import statements as cninfo
from fundforge.data.providers.eastmoney.api import statements as china
from fundforge.data.providers.nasdaq.api import equity as nasdaq
from fundforge.data.providers.sina.api import statements as sina
from fundforge.data.providers.stockanalysis.api import equity as stockanalysis
from fundforge.data.providers.ths.api import statements as ths
from fundforge.data.providers.tradingview.api import equity as tradingview
from fundforge.data.providers.yahoo.api import equity as yahoo

_POOL = ThreadPoolExecutor(max_workers=6, thread_name_prefix="stock-detail")


def choose(candidates, source):
    if source == "auto":
        return candidates
    selected = [(name, fn) for name, fn in candidates if name == source]
    if not selected:
        raise invalid("Unsupported source for this market, period or capability")
    return selected


def _text(value):
    return value.strip() if isinstance(value, str) and value.strip() not in ("", "--", "-", "nan") else None


def _profile(row):
    if not row or not _text(row.get("name")):
        return None
    result = {
        key: _text(row.get(key))
        for key in (
            "name",
            "sector",
            "industry",
            "country",
            "domicile",
            "exchange",
            "currency",
            "financial_currency",
            "description",
            "website",
            "listed_on",
            "founded",
        )
    }
    result["employees"] = number(row.get("employees"))
    return result


def _valuation(row):
    if not row:
        return None
    values = {
        k: number(row.get(k))
        for k in (
            "market_cap",
            "pe_reported",
            "pe_ttm",
            "forward_pe",
            "pb",
            "ps_ttm",
            "dividend_yield_pct",
            "enterprise_value",
            "ev_ebitda",
        )
    }
    if (values["market_cap"] or 0) <= 0:
        values["market_cap"] = None
    if not any(v is not None for v in values.values()):
        return None
    return dict(
        values,
        as_of=quote_time(row.get("as_of")),
        currency=_text(row.get("currency")),
        financial_currency=_text(row.get("financial_currency")),
    )


def _dividends(rows, start, end):
    result = {}
    for row in rows:
        stamp = date_text(row.get("ex_date"))
        if not _text(row.get("currency")):
            continue
        value = number(row.get("cash_per_share"))
        if not stamp or stamp < start or (end and stamp > end) or not value or value <= 0:
            continue
        key = (stamp, row.get("currency"), value, row.get("payment_date"))
        result[key] = dict(row, ex_date=stamp, cash_per_share=value)
    return sorted(result.values(), key=lambda r: r["ex_date"], reverse=True)


def _statements(rows, sections, limit):
    by_date = {}
    for row in rows:
        stamp = date_text(row["date"])
        currency = _text(row.get("currency"))
        section = row["section"]
        if not stamp or not currency or not re.fullmatch("[A-Z]{3}", currency) or section not in sections:
            continue
        values = {key: number(row["values"].get(key)) for key in FIELDS[section]}
        if not any(v is not None for v in values.values()):
            continue
        if values.get("capital_expenditure") is not None:
            values["capital_expenditure"] = -abs(values["capital_expenditure"])
            if values["free_cash_flow"] is None and values["operating_cash_flow"] is not None:
                values["free_cash_flow"] = values["operating_cash_flow"] + values["capital_expenditure"]
        if values.get("dividends_paid") is not None:
            values["dividends_paid"] = -abs(values["dividends_paid"])
        record = by_date.setdefault(stamp, {"period_end": stamp, "currency": currency, "reported_at": None})
        if record["currency"] != currency:
            raise ValueError("Inconsistent statement currencies")
        if row.get("reported_at"):
            record["reported_at"] = max(record["reported_at"] or "", row["reported_at"])
        record[section] = values
    return [by_date[d] for d in sorted(by_date, reverse=True) if all(k in by_date[d] for k in sections)][
        :limit
    ]


def _eastmoney_valuation(code):
    row = prices.eastmoney_quote(code)
    if row:
        return {
            "currency": row["currency"],
            "as_of": row["as_of"],
            "market_cap": row.get("marketCap"),
            "pb": row.get("pb"),
            "pe_reported": row.get("pe"),
        }


def _tencent_valuation(code):
    fetch = {"CN": prices.tencent_quote, "HK": prices.hk_quote, "US": prices.us_quote}[market(code)]
    row = fetch(code)
    if row and (market(code) != "CN" or row["code"] == code[2:]):
        return {
            "currency": row.get("currency", "CNY"),
            "as_of": row.get("as_of"),
            "market_cap": row.get("marketCap"),
            "pe_reported": row.get("pe"),
        }


def _ak():
    return os.getenv("DISABLE_AKSHARE_FALLBACK") != "1"


class EquityResearch:
    def search_stocks(self, keyword: str, limit: int = 20) -> list:
        term = keyword.strip()
        if not 1 <= len(term) <= 64 or type(limit) != int or not 1 <= limit <= 30:
            raise invalid("Expected a stock name or ticker and limit 1..30")
        result = self._query(
            ("stock_search", term.casefold()),
            [("search", lambda: search.lookup(term))],
            lambda rows: rows,
            False,
            ttl=600,
        )
        return result["data"][:limit]

    def _stock(self, code, key, candidates, normalize, source, refresh, ttl=3600):
        result = self._query((code, *key, source), choose(candidates, source), normalize, refresh, ttl=ttl)
        return dict(result, symbol=code, market=market(code))

    def company_profile(self, code: str, *, source: str = "auto", refresh: bool = False) -> dict:
        code = symbol(code)
        region = market(code)
        options = []
        if region == "CN" and _ak():
            options.append(("cninfo", lambda: cninfo.cn_profile(code)))
        if region == "HK" and _ak():
            options.append(("eastmoney", lambda: china.hk_profile(code)))
        if region == "US":
            options.append(("nasdaq", lambda: nasdaq.profile(code)))
        options.append(("yfinance", lambda: yahoo.profile(code)))
        if tradingview.supports(code):
            options.append(("tradingview", lambda: tradingview.profile(code)))
        return self._stock(code, ("profile",), options, _profile, source, refresh, 86400)

    def valuation(self, code: str, *, source: str = "auto", refresh: bool = False) -> dict:
        code = symbol(code)
        options = [("yfinance", lambda: yahoo.valuation(code))]
        if tradingview.supports(code):
            options.append(("tradingview", lambda: tradingview.valuation(code)))
        if market(code) in ("CN", "HK"):
            options.append(("eastmoney", lambda: _eastmoney_valuation(code)))
        if market(code) == "US":
            options.append(("nasdaq", lambda: nasdaq.valuation(code)))
        if market(code) in ("CN", "HK") or re.fullmatch("[A-Z]{1,6}", code):
            options.append(("tencent", lambda: _tencent_valuation(code)))
        return self._stock(code, ("valuation",), options, _valuation, source, refresh, 300)

    def financial_statements(
        self,
        code: str,
        period: str = "annual",
        statement: str = "all",
        limit: int = 5,
        *,
        source: str = "auto",
        refresh: bool = False,
    ) -> dict:
        code = symbol(code)
        if (
            period not in ("annual", "quarterly", "ytd")
            or statement not in ("all", *SECTIONS)
            or type(limit) != int
            or not 1 <= limit <= 20
        ):
            raise invalid("Expected annual/quarterly/ytd, all/income/balance_sheet/cash_flow and limit 1..20")
        region = market(code)
        sections = SECTIONS if statement == "all" else (statement,)
        options = []
        if region == "CN":
            if period != "quarterly" and _ak():
                options.append(("sina", lambda: sina.sina_statements(code, period, sections)))
            options.append(("eastmoney", lambda: china.mainland_statements(code, period, sections, limit)))
        if region == "HK" and period != "quarterly" and _ak():
            options.append(("eastmoney", lambda: china.hk_statements(code, period, sections)))
        if period != "ytd":
            if region == "US":
                options.append(("nasdaq", lambda: nasdaq.financials(code, period, sections)))
            options.append(("yfinance", lambda: yahoo.financials(code, period, sections)))
            if stockanalysis.supports(code) or region == "US":
                options.append(("stockanalysis", lambda: stockanalysis.financials(code, period, sections)))
        if not options:
            raise invalid("No cumulative statements for this market")
        result = self._stock(
            code,
            ("financials", period, statement, limit),
            options,
            lambda rows: _statements(rows, sections, limit),
            source,
            refresh,
        )
        return dict(result, statement=statement, period=period, unit="currency_units")

    def dividends(
        self,
        code: str,
        start_date: str = "",
        end_date: str = "",
        *,
        source: str = "auto",
        refresh: bool = False,
    ) -> dict:
        code = symbol(code)
        start, end = bounds(start_date, end_date)
        region = market(code)
        options = []
        if region == "CN" and _ak():
            options.extend(
                [("sina", lambda: sina.cn_dividends(code)), ("cninfo", lambda: cninfo.cn_dividends(code))]
            )
        if region == "HK" and _ak():
            options.extend(
                [("eastmoney", lambda: china.hk_dividends(code)), ("ths", lambda: ths.hk_dividends(code))]
            )
        if region == "US":
            options.append(("nasdaq", lambda: nasdaq.dividends(code)))
        options.append(("yfinance", lambda: yahoo.dividends(code)))
        if stockanalysis.supports(code) or region == "US":
            options.append(("stockanalysis", lambda: stockanalysis.dividends(code)))
        result = self._stock(
            code,
            ("dividends", start, end),
            options,
            lambda rows: _dividends(rows, start, end),
            source,
            refresh,
        )
        return dict(
            result,
            unit="cash_per_share",
            basis="provider_split_adjusted"
            if result["source"] in ("yfinance", "stockanalysis")
            else "reported",
        )

    def stock_detail(
        self, code: str, period: str = "annual", limit: int = 5, *, refresh: bool = False
    ) -> dict:
        code = symbol(code)
        if period not in ("annual", "quarterly") or type(limit) != int or not 1 <= limit <= 20:
            raise invalid("Expected annual or quarterly and limit 1..20")
        calls = {
            "quote": self.quote,
            "profile": self.company_profile,
            "valuation": self.valuation,
            "dividends": self.dividends,
        }
        jobs = {k: _POOL.submit(fn, code, refresh=refresh) for k, fn in calls.items()}
        jobs["financials"] = _POOL.submit(
            self.financial_statements, code, period, limit=limit, refresh=refresh
        )
        results = {k: job.result() for k, job in jobs.items()}
        missing = [k for k, r in results.items() if not r["success"]]
        return {
            "success": len(missing) < len(results),
            "symbol": code,
            "market": market(code),
            "period": period,
            "sections": results,
            "missing": missing,
            "partial": bool(missing) and len(missing) < len(results),
        }
