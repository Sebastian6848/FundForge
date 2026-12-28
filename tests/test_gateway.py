import json
import subprocess
import sys
from datetime import date
from unittest.mock import Mock

import pytest
import requests

from fundforge import DataGateway, FundForge
from fundforge.core.errors import ServiceError
from fundforge.data.cleaning.series import symbol
from fundforge.data.funds import nav
from fundforge.data.gateway import gateway
from fundforge.data.markets import prices
from fundforge.data.providers.data_bridge.mapper import map_holdings
from fundforge.data.providers.tencent import client as tencent
from fundforge.data.providers.ths import funds as ths


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("600519.SH", "sh600519"),
        ("sh600519", "sh600519"),
        ("000001", "sz000001"),
        ("510300", "sh510300"),
        ("920001.BJ", "bj920001"),
        ("00700", "0700.HK"),
        ("hk00700", "0700.HK"),
        ("0700.hk", "0700.HK"),
        ("aapl", "AAPL"),
        ("7203.T", "7203.T"),
        ("^GSPC", "^GSPC"),
        ("brk-b", "BRK-B"),
    ],
)
def test_market_symbols(raw, expected):
    assert symbol(raw) == expected


@pytest.mark.parametrize(
    "kwargs",
    [
        {"code": "600519.SZ"},
        {"code": "../q"},
        {"code": "AAPL", "adjust": "hfq"},
        {"code": "AAPL", "period": "1m"},
        {"code": "600519", "start_date": "20240230"},
        {"code": "600519", "start_date": "20240203", "end_date": "20240201"},
    ],
)
def test_invalid_requests_do_not_fetch(kwargs):
    with pytest.raises(ServiceError) as failure:
        DataGateway().kline(**kwargs)
    assert failure.value.status == 400


def test_nav_fallback_quality_and_dates(monkeypatch):
    monkeypatch.setattr(nav, "bridge_nav", lambda *_: [{"date": "2024-02-01", "nav": 2}])
    source = Mock(
        return_value=[
            {"date": "20240202", "nav": "1.24"},
            {"date": "2024-02-01", "nav": 1},
            {"date": "20240131", "nav": 1},
            {"date": "20240201", "nav": "1.23", "dailyReturn": "0.2"},
            {"date": "20240202", "nav": "NaN"},
            {"date": "20240230", "nav": "1"},
        ]
    )
    monkeypatch.setattr(nav, "ths_nav", source)
    result = DataGateway().nav_history("1", "20240201", "2024-02-02", minimum=2)
    source.assert_called_once_with("000001")
    assert result["source"] == "ths"
    assert result["failed_sources"] == ["data_service"]
    assert result["data"] == [
        {"date": "2024-02-01", "net_worth": 1.23, "equity_return": 0.2, "dividend": None},
        {"date": "2024-02-02", "net_worth": 1.24, "equity_return": None, "dividend": None},
    ]


def test_ths_checks_identity(monkeypatch):
    monkeypatch.setattr(ths, "profile", lambda code: {"basic_info": {"is_hb": False}})
    monkeypatch.setattr(ths, "get", lambda url: 'var dwjz_000001=[["20240102","1.1"]];')
    assert nav.ths_nav("000001") == [{"date": "20240102", "nav": "1.1"}]
    assert nav.ths_nav("000002") == []


def test_nav_provider_failure_has_no_token(monkeypatch):
    monkeypatch.setenv("TUSHARE_TOKEN", "secret")
    monkeypatch.setenv("DISABLE_AKSHARE_FALLBACK", "1")
    for fn in ("bridge_nav", "ths_nav", "tushare_nav"):
        monkeypatch.setattr(nav, fn, Mock(side_effect=RuntimeError("secret")))
    result = DataGateway().nav_history("110022")
    assert not result["success"] and result["data"] == []
    assert result["failed_sources"] == ["data_service", "ths", "tushare"]
    assert "secret" not in json.dumps(result)


def test_quote_cache_recovery_and_units(monkeypatch):
    q = Mock(
        side_effect=[
            {"price": 0, "code": "600519"},
            {"price": 8, "code": "600519", "volume": 2, "amount": 3, "marketCap": 4},
        ]
    )
    monkeypatch.setattr(tencent, "get_realtime_quote", q)
    monkeypatch.setattr(
        prices, "sina_quote", lambda _: {"code": "600519", "price": "12", "prevClose": "10", "volume": 400}
    )
    data = DataGateway()
    first = data.quote("600519")
    assert first["source"] == "sina" and first["data"]["changePercent"] == 20
    first["data"]["price"] = 999
    assert data.quote("sh600519")["data"]["price"] == 12
    recovered = data.quote("600519.SH", refresh=True)
    assert recovered["source"] == "tencent"
    assert recovered["data"]["volume"] == 200
    assert recovered["data"]["amount"] == 30000
    assert recovered["data"]["marketCap"] == 400000000


def test_yahoo_closed_interval_and_timezone(monkeypatch):
    import pandas as pd
    import yfinance as yf

    ticker = Mock()
    ticker.history.return_value = pd.DataFrame(
        [{"Open": 4, "High": 6, "Low": 3, "Close": 5, "Volume": 250}],
        index=pd.DatetimeIndex(["2024-02-01"], tz="Asia/Tokyo"),
    )
    factory = Mock(return_value=ticker)
    monkeypatch.setattr(yf, "Ticker", factory)
    result = DataGateway().kline("7203.T", "weekly", "none", "20240201", "20240201")
    factory.assert_called_once_with("7203.T")
    ticker.history.assert_called_once_with(
        start="2024-02-01", end="2024-02-02", interval="1wk", auto_adjust=False, timeout=8
    )
    assert result["source"] == "yfinance" and result["data"][0]["date"] == date(2024, 2, 1).isoformat()


def test_kline_invalid_ohlc_and_empty_trigger_fallback(monkeypatch):
    bar = {"date": "20240201", "open": 1, "close": 2, "high": 3, "low": 1, "volume": "10"}
    monkeypatch.setattr(tencent, "get_kline", lambda *a, **k: [dict(bar, high=1)])
    monkeypatch.setattr(prices.eastmoney_prices.market, "get_a_stock_kline", lambda *a, **k: [])
    monkeypatch.setenv("DISABLE_AKSHARE_FALLBACK", "1")
    backup = Mock(return_value=[bar])
    monkeypatch.setattr(prices, "bao_bars", backup)
    result = DataGateway().kline("000001", "monthly", "hfq")
    backup.assert_called_once_with("sz000001", "monthly", "hfq", "", "")
    assert result["failed_sources"] == ["tencent", "eastmoney"]
    assert result["data"][0]["volume"] == 10


def test_no_unadjusted_substitution(monkeypatch):
    monkeypatch.setattr(
        tencent,
        "get_json",
        lambda *a, **k: {"code": 0, "data": {"sh600519": {"day": [["2024-01-01", 2, 2, 2, 2, 2]]}}},
    )
    assert not tencent.get_kline("600519", adjust="qfq")
    assert tencent.get_kline("600519", adjust="none")


def test_http_and_sdk_use_same_data(monkeypatch):
    from apps.api.main import create_app

    monkeypatch.setattr(gateway._queries, "_cache", {})
    fetch = Mock(return_value=[{"date": "2024-02-01", "open": 1, "close": 2, "high": 3, "low": 1, "volume": "10"}])
    monkeypatch.setattr(tencent, "get_kline", fetch)
    result = FundForge.kline("sh600519")
    assert result["data"][0]["volume"] == 1000
    client = create_app(initialize_database=False).test_client()
    row = client.get("/api/stock/600519.SH/kline").json["data"][0]
    assert row["date"] == "20240201" and row["volume"] == 10
    assert client.get("/api/stock/600519/kline?period=minute").status_code == 400
    fetch.assert_called_once()


def test_holdings_units():
    portfolio = map_holdings({"data": {"items": [{"stockCode": "600519", "ratio": 0.035}], "bondCodes": ["1"]}})
    assert portfolio["stock_codes"][0]["ratio"] == 3.5
    assert portfolio["bond_codes"] == ["1"]


def test_sdk_import_is_headless(tmp_path):
    subprocess.run(
        [
            sys.executable,
            "-c",
            """import sys
from fundforge import DataGateway, FundForge
assert not {"flask","mcp","apps.api","yfinance","akshare","baostock"}.intersection(sys.modules)
assert isinstance(FundForge.data,DataGateway)
""",
        ],
        check=True,
        cwd=tmp_path,
    )


def test_tushare_optional_adapter(monkeypatch):
    monkeypatch.setenv("TUSHARE_TOKEN", "local-test-token")
    monkeypatch.setattr(nav, "bridge_nav", lambda *_: [])
    monkeypatch.setattr(nav, "ths_nav", lambda *_: [])
    response = Mock()
    response.json.return_value = {"data": {"items": [["20240102", "1.25"]]}}
    post = Mock(return_value=response)
    monkeypatch.setattr(requests, "post", post)
    result = DataGateway().nav_history("1", "2024-01-01", "2024-01-03")
    assert result["source"] == "tushare" and result["data"][0]["net_worth"] == 1.25
    assert post.call_args.kwargs["json"]["params"] == {
        "ts_code": "000001.OF", "start_date": "20240101", "end_date": "20240103"
    }


def test_eastmoney_does_not_return_truncated_pages(monkeypatch):
    responses = []
    for day in ["01", "02"]:
        response = Mock()
        response.json.return_value = {
            "Data": {"LSJZList": [{"FSRQ": "2024-01-" + day, "DWJZ": "1.12"}]},
            "TotalCount": 2,
        }
        responses.append(response)
    get = Mock(side_effect=responses)
    monkeypatch.setattr(requests, "get", get)
    assert len(nav.eastmoney_nav("110022", "2024-01-01", "2024-01-02")) == 2
    assert get.call_args.kwargs["params"]["pageIndex"] == 2


def test_hk_tencent_shares_and_time(monkeypatch):
    row = {"code": "00700", "price": 20, "volume": 300, "marketCap": 100, "amount": 6000, "as_of": "2024/01/01 11:30:00"}
    monkeypatch.setattr(tencent, "get_realtime_quote", lambda code: row)
    result = DataGateway().quote("hk00700")["data"]
    assert result["as_of"] == "2024-01-01T11:30:00"
    assert result["volume"] == 300 and result["amount"] == 6000 and result["currency"] == "HKD"


def test_research_fetches_every_time_without_database_or_stale_fallback(monkeypatch):
    rankings = Mock(return_value={"data": [], "source": None})
    quotes = Mock(side_effect=[
        [{"fund_code": "510300", "latest_price": 2, "change_percent": 0, "amount": 0}],
        ConnectionError(),
    ])
    monkeypatch.setattr(gateway, "rankings", rankings)
    monkeypatch.setattr(gateway, "etf_quotes", quotes)
    sdk = FundForge(lambda: pytest.fail("database opened"))
    first = sdk.research_dashboard()
    assert first["etf_tracking"]["summary"]["flat"] == 1
    assert first["etf_tracking"]["summary"]["total_amount"] == 0
    assert sdk.research_dashboard()["etf_tracking"]["items"] == []
    assert quotes.call_count == 2 and rankings.call_count == 14
    assert all(call.kwargs["fresh"] for call in rankings.call_args_list)


def test_research_http_bypasses_response_cache(monkeypatch):
    from fundforge.data.cache import http

    request = Mock(side_effect=[Mock(content=body) for body in [b"old", b"first", b"second"]])
    monkeypatch.setattr(requests, "get", request)
    monkeypatch.setattr(http, "_cache", http.OrderedDict())
    url = "https://research.invalid/test"
    assert http.get(url) == "old"
    assert http.get(url, ttl=0) == "first"
    assert http.get(url, ttl=0) == "second"
    assert http.get(url) == "old"


@pytest.mark.parametrize("ticker,key,factor", [
    ("000001", "sz000001", 100), ("688981", "sh688981", 1),
    ("920001", "bj920001", 100), ("00700", "hk00700", 1),
])
def test_minute_prices_and_cache(monkeypatch, ticker, key, factor):
    from apps.api.main import create_app

    monkeypatch.setattr(gateway._queries, "_cache", {})
    session = {"date": "20250401", "data": ["0930 10 5", "0931 11 8 850", "0932 0 9", "0933 11 10"]}
    fetch = Mock(return_value={"data": {key: {"data": session}}})
    monkeypatch.setattr(tencent, "get_json", fetch)
    result = FundForge.stock_intraday(ticker)
    assert [r["volume"] for r in result["data"]] == [5 * factor, 3 * factor, factor]
    client = create_app(initialize_database=False).test_client()
    path = f"/api/stock/{ticker}/intraday"
    row = client.get(path).json["data"][1]
    assert row == {"date": "2025-04-01", "time": "09:31", "price": 11,
                   "volume": 3 if key.startswith("hk") else 3 * factor / 100}
    fetch.assert_called_once()
    assert client.get(path + "?refresh=1").status_code == 200
    assert fetch.call_count == 2


def test_minute_fallback_isolates_sessions(monkeypatch):
    from fundforge.data.markets import market

    monkeypatch.setattr(market, "tencent_minutes", lambda code: [])
    rows = [
        {"date": "2025-04-01", "time": "15:00", "price": 10},
        {"date": "2025-04-02", "time": "09:31", "price": 12, "volume": -1},
        {"date": "2025-04-02", "time": "09:30", "price": 11},
        {"date": "2025-04-02", "time": "09:31", "price": float("nan")},
        {"date": "2025-04-02", "time": "25:01", "price": 13},
    ]
    monkeypatch.setattr(market, "yahoo_minutes", lambda code: rows)
    api = DataGateway()
    result = api.stock_intraday("000001")
    assert result["fallback"] and result["upstream"] == "yahoo"
    assert [r["price"] for r in result["data"]] == [11, 12]
    assert result["data"][-1]["volume"] is None
    assert not api.stock_intraday("000001", source="tencent")["success"]
