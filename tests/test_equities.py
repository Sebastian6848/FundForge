"""Offline contracts for equity research and market-specific units."""

import json
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
import requests

from fundforge import DataGateway, FundForge
from fundforge.core.errors import ServiceError
from fundforge.data.cleaning import listings as world
from fundforge.data.cleaning.equity import dividend, statement
from fundforge.data.markets import prices
from fundforge.data.providers.eastmoney.equity import statements as china
from fundforge.data.providers.nasdaq import equity as nasdaq
from fundforge.data.providers.stockanalysis import equity as stockanalysis
from fundforge.data.providers.tradingview import equity as tradingview
from fundforge.data.providers.yahoo import equity as yahoo


def frame(*records):
    return SimpleNamespace(to_dict=lambda orient: list(records))


def test_china_dividends_and_fallback(monkeypatch):
    monkeypatch.delenv("DISABLE_AKSHARE_FALLBACK", raising=False)
    api = SimpleNamespace(
        stock_dividend_cninfo=lambda symbol: frame(
            {"派息比例": "28.35", "除权日": "2024-01-03"}, {"派息比例": "nan", "除权日": "2024-02-03"}
        ),
        stock_history_dividend_detail=lambda **kw: frame(
            {"进度": "实施", "派息": 10, "除权除息日": "20240104"},
            {"进度": "预案", "派息": 50, "除权除息日": "20240104"},
        ),
        stock_hk_dividend_payout_em=lambda symbol: frame(
            {"分红方案": "每股派港币5.3元", "除净日": "2024-01-03"},
            {"分红方案": "每股1元", "除净日": "2024-01-03"},
        ),
        stock_hk_fhpx_detail_ths=lambda symbol: frame({"方案": "每股10港仙", "除净日": "2024-01-04"}),
    )
    monkeypatch.setitem(sys.modules, "akshare", api)
    g = DataGateway()
    assert g.dividends("600519")["source"] == "sina"
    assert g.dividends("600519", source="cninfo")["data"] == [dividend("20240103", 2.835, "CNY")]
    assert g.dividends("600519", "20240104", "20240104")["data"] == [dividend("20240104", 1, "CNY")]
    assert g.dividends("00700")["data"] == [dividend("20240103", 5.3, "HKD")]
    result = g.dividends("0700.HK", "20240104")
    assert result["failed_sources"] == ["eastmoney"] and result["source"] == "ths"
    assert result["data"] == [dividend("20240104", 0.1, "HKD")]


def test_statement_currency_period_completeness_and_sign(monkeypatch):
    rows = [
        statement("income", "20241231", "CNY", {"revenue": 10}),
        statement("balance_sheet", "20241231", "HKD", {"total_assets": 20}),
    ]
    monkeypatch.delenv("DISABLE_AKSHARE_FALLBACK", raising=False)
    monkeypatch.setattr(china, "hk_statements", lambda *_: rows)
    monkeypatch.setattr(
        yahoo,
        "financials",
        lambda *_: [
            rows[0],
            statement("balance_sheet", "20241231", "CNY", {"total_assets": 20}),
            statement(
                "cash_flow", "20241231", "CNY", {"capital_expenditure": 3, "free_cash_flow": float("inf")}
            ),
            statement("income", "20251231", "CNY", {"revenue": 15}),
        ],
    )
    result = DataGateway().financial_statements("00700")
    assert result["failed_sources"] == ["eastmoney"] and result["source"] == "yfinance"
    (row,) = result["data"]
    assert row["currency"] == "CNY" and row["period_end"] == "2024-12-31"
    assert row["cash_flow"]["capital_expenditure"] == -3 and row["cash_flow"]["free_cash_flow"] is None
    json.dumps(result, allow_nan=False)


def test_mainland_single_quarter_and_ytd(monkeypatch):
    def fetch(url, params, timeout):
        if url.endswith("Index"):
            return SimpleNamespace(raise_for_status=lambda: None, content=b'<input id="hidctype" value="4">')
        row = {"REPORT_DATE": "2024-06-30", "SECURITY_CODE": "600519", "CURRENCY": "CNY"}
        if url.endswith("lrbAjaxNew"):
            single = params["reportType"] == "2"
            row.update(REPORT_TYPE="二季度" if single else "中报", TOTAL_OPERATE_INCOME=5 if single else 9)
        return SimpleNamespace(raise_for_status=lambda: None, json=lambda: {"data": [row]})

    monkeypatch.setattr(china.requests, "get", fetch)
    g = DataGateway()
    for period, amount in [("quarterly", 5), ("ytd", 9)]:
        result = g.financial_statements("600519", period, "income", source="eastmoney")
        assert result["data"][0]["income"]["revenue"] == amount
    assert not g.financial_statements("600519", "annual", "income", source="eastmoney")["success"]


def test_nasdaq_thousands_and_ex_date(monkeypatch):
    def fetch(code, endpoint):
        if "dividends" in endpoint:
            return {
                "dividends": {
                    "rows": [
                        {"type": "Cash", "exOrEffDate": "3/2/2024", "amount": "$0.10"},
                        {"type": "Stock", "exOrEffDate": "3/2/2024", "amount": 5},
                    ]
                }
            }
        assert endpoint.endswith("frequency=2")
        return {
            "incomeStatementTable": {
                "headers": {"value1": "Period Ending:", "value2": "3/30/2024"},
                "rows": [
                    {"value1": "Total Revenue", "value2": "$1,000"},
                    {"value1": "Net Income", "value2": "-$17"},
                ],
            }
        }

    monkeypatch.setattr(nasdaq, "fetch", fetch)
    g = DataGateway()
    result = g.financial_statements("AAPL", "quarterly", "income", source="nasdaq")
    income = result["data"][0]["income"]
    assert income["revenue"] == 1000000 and income["net_income"] == -17000 and income["basic_eps"] is None
    assert g.dividends("AAPL", source="nasdaq")["data"] == [dividend("20240302", 0.1, "USD")]


def test_world_listing_and_adjustment(monkeypatch):
    def get(url, **params):
        if "tradingview" in url:
            assert params["symbol"] == "TSE:7203"
            return SimpleNamespace(
                json=lambda: {
                    "name": "7203",
                    "exchange": "TSE",
                    "currency": "JPY",
                    "close": 10,
                    "change_abs": 2,
                    "update_mode": "delayed_streaming_900",
                    "last_bar_update_time": 1704067200,
                }
            )
        assert "TYO-7203" in url
        return SimpleNamespace(
            json=lambda: {"data": [{"t": "2024-01-01", "o": 10, "h": 12, "l": 9, "c": 10, "a": 5, "v": 101}]}
        )

    monkeypatch.setattr(tradingview, "get", get)
    monkeypatch.setattr(stockanalysis, "get", get)
    g = DataGateway()
    q = g.quote("7203.T", source="tradingview")["data"]
    assert q["as_of"] == "2024-01-01T09:00:00+09:00" and q["kind"] == "delayed" and q["prevClose"] == 8
    r = g.kline("7203.T", source="stockanalysis")
    assert r["data"][0]["high"] == 6 and r["data"][0]["volume"] == 101 and r["currency"] == "JPY"
    assert g.kline("7203.T", adjust="none", source="stockanalysis")["data"][0]["high"] == 12


def test_world_financials_do_not_scale_twice_or_include_ttm(monkeypatch):
    body = 'uid:"TYO-7203",period:"annual",Financials in millions JPY. financialData:{datekey:["TTM","2024-03-31"],revenue:[18,15000000],epsBasic:[2,1.5]}'
    monkeypatch.setattr(stockanalysis, "get", lambda *a, **kw: SimpleNamespace(content=body.encode()))
    g = DataGateway()
    r = g.financial_statements("7203.T", statement="income", source="stockanalysis")
    (row,) = r["data"]
    assert row["income"]["revenue"] == 15000000 and row["income"]["basic_eps"] == 1.5
    assert not g.financial_statements("7203.T", "quarterly", "income", source="stockanalysis")["success"]
    assert not g.financial_statements("7204.T", statement="income", source="stockanalysis")["success"]


def test_mainland_source_isolation_and_hk_shares(monkeypatch):
    get = Mock(
        return_value=[{"date": "2024-03-01", "open": 1, "high": 3, "low": 1, "close": 2, "volume": 45}]
    )
    monkeypatch.setattr(prices.eastmoney_prices.market, "get_a_stock_kline", get)
    g = DataGateway()
    assert g.kline("600519", source="eastmoney")["data"][0]["volume"] == 4500
    assert g.kline("00700", source="eastmoney")["data"][0]["volume"] == 45
    assert get.call_args.args[0] == "116.00700"
    monkeypatch.setattr(prices.tencent_prices.tencent, "get_kline", lambda *a, **kw: [])
    assert not g.kline("600519", source="tencent")["success"]


def test_profile_cache_and_refresh(monkeypatch):
    lookup = Mock(side_effect=[{"name": "ABC"}, {"name": "XYZ"}])
    monkeypatch.setattr(nasdaq, "profile", lookup)
    g = DataGateway()
    g.company_profile("AAPL")["data"]["name"] = "modified"
    assert g.company_profile("aapl")["data"]["name"] == "ABC"
    assert g.company_profile("AAPL", refresh=True)["data"]["name"] == "XYZ"


def test_stock_detail_partial(monkeypatch):
    monkeypatch.setattr(prices, "yahoo_quote", lambda code: {"code": code, "price": 10, "currency": "EUR"})
    monkeypatch.setattr(yahoo, "profile", lambda code: {"name": "Example"})
    monkeypatch.setattr(yahoo, "valuation", Mock(side_effect=RuntimeError("private")))
    monkeypatch.setattr(tradingview, "valuation", lambda code: {"market_cap": float("nan")})
    monkeypatch.setattr(yahoo, "dividends", lambda code: [dividend("20240101", 1, "EUR")])
    monkeypatch.setattr(
        yahoo, "financials", lambda *_: [statement("income", "20231231", "EUR", {"revenue": 1})]
    )
    monkeypatch.setattr(stockanalysis, "financials", lambda *_: [])
    r = DataGateway().stock_detail("SAP.DE")
    assert r["success"] and r["partial"] and r["missing"] == ["valuation", "financials"]
    assert "private" not in json.dumps(r, allow_nan=False)


@pytest.mark.parametrize(
    "kwargs",
    [{"period": "ytd"}, {"limit": True}, {"limit": 21}, {"statement": "invalid"}, {"source": "sina"}],
)
def test_unsupported_input(kwargs):
    with pytest.raises(ServiceError):
        DataGateway().financial_statements("AAPL", **kwargs)


def test_sdk_and_http(monkeypatch):
    from apps.api.main import create_app

    client = create_app(initialize_database=False).test_client()
    monkeypatch.setattr(
        yahoo,
        "info",
        lambda code: {
            "currency": "HKD",
            "financialCurrency": "CNY",
            "trailingPE": 12.5,
            "dividendYield": 2.3,
            "enterpriseValue": 100,
        },
    )
    data = FundForge.valuation("0700.HK", source="yfinance", refresh=True)["data"]
    assert data["pe_ttm"] == 12.5 and data["dividend_yield_pct"] == 2.3 and data["enterprise_value"] is None
    assert client.get("/api/stock/00700/valuation?source=yfinance").json["data"] == data
    assert client.get("/api/stock/AAPL/financials?limit=x").status_code == 400
    assert client.get("/api/stock/AAPL/dividends?startDate=20250230").status_code == 400


def test_yahoo_unavailable_without_alias_retries(monkeypatch):
    monkeypatch.setattr(prices, "yahoo_quote", Mock(side_effect=ValueError("private")))
    monkeypatch.setattr(tradingview, "quote", lambda code: {"code": code, "price": 8, "currency": "EUR"})
    result = DataGateway().quote("SAP.DE")
    assert result["upstream"] == "tradingview" and result["failed_sources"] == ["yfinance"]
    monkeypatch.setattr(
        prices,
        "sina_bars",
        lambda *args: [{"date": "20240101", "open": 1, "high": 2, "low": 1, "close": 2, "volume": 100}],
    )
    monkeypatch.delenv("DISABLE_AKSHARE_FALLBACK", raising=False)
    assert DataGateway().kline("00700", source="akshare_sina")["upstream"] == "sina"


def test_nasdaq_timestamp_and_instrument(monkeypatch):
    row = {
        "symbol": "AAPL",
        "companyName": "Apple",
        "exchange": "NASDAQ",
        "primaryData": {
            "lastSalePrice": "$200.00",
            "lastTradeTimestamp": "Dec 24, 2024",
            "volume": "1,234",
            "isRealTime": False,
        },
    }
    monkeypatch.setattr(nasdaq, "fetch", lambda *a: row)
    g = DataGateway()
    assert not g.quote("AMD", source="nasdaq")["success"]
    q = g.quote("AAPL", source="nasdaq")["data"]
    assert q["as_of"] == "2024-12-24" and q["kind"] == "delayed" and q["volume"] == 1234


def test_cross_market_search(monkeypatch):
    from apps.api.main import create_app
    from fundforge.data.markets import search

    response = Mock()
    response.json.return_value = {
        "QuotationCodeTable": {
            "Data": [
                {"Classify": "UsStock", "Code": "TM", "Name": "丰田汽车", "JYS": "NYSE"},
                {"Classify": "Index", "Code": "000001", "Name": "上证指数"},
            ]
        }
    }
    monkeypatch.setattr(requests, "get", Mock(return_value=response))
    monkeypatch.setattr(
        search,
        "yahoo",
        lambda q: [
            ("TM", "Toyota", None, "NYSE"),
            ("7203.T", "Toyota Motor", None, "Tokyo"),
            ("bad/code", "bad", None, None),
        ],
    )
    rows = FundForge.search_stocks("Toyota")
    assert {row["symbol"] for row in rows} == {"TM", "7203.T"} and len(rows) == 2
    assert next(row for row in rows if row["symbol"] == "TM")["source"] == "eastmoney"
    client = create_app(initialize_database=False).test_client()
    assert client.get("/api/stock/search?q=Toyota").json == rows
    assert client.get("/api/stock/search?q=").status_code == 400


def test_chinese_search_fallback(monkeypatch):
    from fundforge.data.markets import search

    monkeypatch.setattr(search, "eastmoney", Mock(side_effect=ValueError("unavailable")))
    response = Mock()
    response.text = "v_hint=" + json.dumps(
        "sh~000001~指数~zs~ZS^sz~002594~比亚迪~byd~GP-A^hk~01211~比亚迪股份~byd~GP"
    )
    monkeypatch.setattr(requests, "get", Mock(return_value=response))
    monkeypatch.setattr(search, "yahoo", lambda _: pytest.fail("unexpected foreign request"))
    g = DataGateway()
    result = g.search_stocks("比亚迪")
    assert [r["symbol"] for r in result] == ["sz002594", "1211.HK"]
    assert result[1]["exchange"] == "港交所" and result[0]["source"] == "tencent"
    result[0]["name"] = "modified"
    assert g.search_stocks("比亚迪", limit=1)[0]["name"] == "比亚迪"


def test_hk_dual_currency_listing(monkeypatch):
    from fundforge.data.providers.tencent import client as tencent

    fields = [""] * 76
    fields[2], fields[3], fields[75] = "81211", "48.56", "CNY"
    raw = 'v_hk81211="' + "~".join(fields) + '"'
    (row,) = tencent._parse_qt_text(raw)
    assert row["currency"] == "CNY"
    monkeypatch.setattr(tencent, "get_realtime_quote", lambda _: row)
    assert DataGateway().quote("81211.HK", source="tencent")["data"]["currency"] == "CNY"
    assert world.listing_currency("81211.HK") == "CNY"
    assert world.listing_currency("1211.HK") == world.listing_currency("8000.HK") == "HKD"


@pytest.mark.parametrize(
    "query,code,name,category,venue,board",
    [
        ("000001.SZ", "sz000001", "平安银行", "AStock", "80", "深市主板"),
        ("sz300750", "sz300750", "宁德时代", "AStock", "80", "创业板"),
        ("301001", "sz301001", "创业板示例", "AStock", "80", "创业板"),
        ("688981.SH", "sh688981", "中芯国际", "23", "23", "科创板"),
        ("689009", "sh689009", "九号公司-WD", 23, "23", "科创板"),
        ("920001.BJ", "bj920001", "纬达光电", "NEEQ", "81", "北交所"),
    ],
)
def test_mainland_boards(monkeypatch, query, code, name, category, venue, board):
    from fundforge.data.markets import search

    response = Mock()
    response.json.return_value = {
        "QuotationCodeTable": {
            "Data": [
                {"Code": "830000", "Name": "挂牌公司", "Classify": "NEEQ", "JYS": "82"},
                {"Code": code[2:], "Name": name, "Classify": category, "JYS": venue},
                {"Code": "00981", "Name": name, "Classify": "HK"},
            ]
        }
    }
    fetch = Mock(return_value=response)
    monkeypatch.setattr(requests, "get", fetch)
    monkeypatch.setattr(search, "yahoo", lambda q: pytest.fail("unnecessary foreign search"))
    gateway = DataGateway()
    (row,) = gateway.search_stocks(query)
    assert fetch.call_args.kwargs["params"]["input"] == code[2:]
    assert (row["symbol"], row["board"], row["name"]) == (code, board, name)
    assert [r["symbol"] for r in gateway.search_stocks(name)] == [code, "0981.HK"]


def test_star_tencent_search_and_volume(monkeypatch):
    from fundforge.data.markets import search
    from fundforge.data.providers.tencent import client

    monkeypatch.setattr(search, "eastmoney", lambda term: [])
    response = Mock(text='v_hint="sh~688981~中芯国际~zxgj~GP-A-KCB";')
    monkeypatch.setattr(requests, "get", lambda *a, **kw: response)
    gateway = DataGateway()
    assert gateway.search_stocks("中芯国际")[0]["board"] == "科创板"
    monkeypatch.setattr(client, "get_realtime_quote", lambda code: dict(code=code[2:], price=10, volume=1234))
    bar = dict(date="2026-01-05", open=10, high=11, low=9, close=10, volume=1234)
    monkeypatch.setattr(client, "get_kline", lambda *a, **kw: [bar, dict(bar, date="2026-01-06")])
    for code, expected in [("688981", 1234), ("689009", 1234), ("300750", 123400), ("920001", 123400)]:
        assert gateway.quote(code, source="tencent")["data"]["volume"] == expected
        assert gateway.kline(code, source="tencent", adjust="none")["data"][0]["volume"] == expected


def test_beijing_history_skips_single_quote(monkeypatch):
    from fundforge.data.providers.tencent import client

    bar = dict(date="2026-01-05", open=10, high=11, low=9, close=10, volume=1234)
    monkeypatch.setattr(client, "get_kline", lambda *a, **kw: [bar])
    monkeypatch.delenv("DISABLE_AKSHARE_FALLBACK", raising=False)
    fetch = Mock(return_value=[bar, dict(bar, date="2026-01-12")])
    monkeypatch.setattr(prices, "sina_bars", fetch)
    gateway = DataGateway()
    assert not gateway.kline("920001", source="tencent", adjust="none")["success"]
    result = gateway.kline("920001.BJ", period="weekly")
    fetch.assert_called_once_with("bj920001", "weekly", "qfq")
    assert result["source"] == "akshare_sina" and len(result["data"]) == 2
