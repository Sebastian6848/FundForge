import json

import pytest

from apps.api.main import create_app
from fundforge import FundForge
from fundforge.analytics.technical import technical_bars
from fundforge.data.cache import http
from fundforge.data.cleaning.series import series
from fundforge.data.funds.fund_research import _reinvested
from fundforge.data.markets import indicators
from fundforge.data.markets.equities import _statements
from fundforge.data.providers.csindex import api as csi
from fundforge.data.providers.eastmoney.api import indicators as em


def test_positive_sample_and_symbol_guard(monkeypatch):
    rows = [
        {"SECURITY_CODE": "600519", "TRADE_DATE": f"2025-01-0{i}", "PE_TTM": v}
        for i, v in enumerate([-2, 20, 10], 1)
    ]
    monkeypatch.setattr(em, "get", lambda *a, **kw: json.dumps({"success": True, "result": {"data": rows}}))
    result = FundForge.research_series("value", "600519.SH")
    assert result["items"][0]["percentile"] == 50
    assert result["items"][0]["sample"] == 2
    assert result["items"][0]["points"][0][1] == -2
    client = create_app(initialize_database=False).test_client()
    assert client.get("/api/research/series/value?code=600519").json == result
    assert client.get("/api/research/series/value?code=300750").status_code == 502
    assert client.get("/api/research/series/value?code=AAPL").status_code == 400
    assert client.get("/api/research/series/unknown").status_code == 400


def test_index_filters_holidays_and_checks_identity(monkeypatch):
    rows = [
        {"indexCode": "H00300", "tradeDate": d, "close": 10, "indexNameCnAll": "沪深300全收益指数"}
        for d in ["20250101", "20250102"]
    ]
    monkeypatch.setattr(csi, "get", lambda *a, **kw: json.dumps({"data": rows}))
    monkeypatch.setattr(indicators, "_sessions", lambda _: ["2025-01-02"])
    assert FundForge.research_series("total")["items"][0]["points"] == [["2025-01-02", 10]]
    with pytest.raises(ValueError):
        csi.closes("300", "2025-01-01", "2025-01-02")


def test_ecb_cross_rate_only_on_common_dates(monkeypatch):
    csv = """KEY,CURRENCY,TIME_PERIOD,OBS_VALUE
EXR.D.CNY.EUR.SP00.A,CNY,2025-01-02,7.7
EXR.D.USD.EUR.SP00.A,USD,2025-01-02,1.1
EXR.D.CNY.EUR.SP00.A,CNY,2025-01-03,7.8"""
    monkeypatch.setattr(http, "get", lambda *a, **kw: csv)
    eur, usd = FundForge.research_series("fx")["items"]
    assert len(eur["points"]) == 2
    assert usd["points"] == [["2025-01-02", 7]]


def test_reinvestment_survives_cleaning_and_skips_splits():
    points = [
        {"date": "2025-01-02", "net_worth": 1},
        {"date": "2025-01-03", "net_worth": 0.9, "cash_dividend": 0.1},
    ]
    detail = {"basic_info": {}, "dividends": [{"ex_date": "2025-01-03", "cash_per_10": 1}]}
    _reinvested(dict(detail, splits=[{}]), points)
    assert "reinvested_nav" not in points[-1]
    _reinvested(detail, points)
    last = series(points, nav=True)[-1]
    assert last["reinvested_nav"] == pytest.approx(1)
    assert last["net_worth"] == 0.9 and last["cash_dividend"] == 0.1


def test_technical_warmup_and_no_lookahead():
    rows = [{"close": i, "low": i - 1, "high": i + 1} for i in range(2, 52)]
    out = technical_bars(rows)
    assert "indicators" not in rows[0]
    assert out[:35] == technical_bars(rows[:35])
    assert out[3]["indicators"] == {}
    assert out[19]["indicators"]["MA20"] == 11.5
    assert out[14]["indicators"]["ATR14"] == 2
    assert out[14]["indicators"]["RSI14"] == 100
    assert "MACD" not in out[32]["indicators"] and "MACD" in out[33]["indicators"]


def test_free_cash_flow():
    row = {
        "section": "cash_flow",
        "currency": "CNY",
        "date": "20251231",
        "values": {"operating_cash_flow": 30, "capital_expenditure": 12},
    }
    assert _statements([row], ["cash_flow"], 1)[0]["cash_flow"]["free_cash_flow"] == 18


def test_margin_units_cross_check_and_retired_flow(monkeypatch):
    row = {
        "SCODE": "300750",
        "DATE": "2025-01-03",
        "RZYE": 200000000,
        "RQYE": 0,
        "RZRQYE": 200000000,
        "RZMRE": 100000000,
        "RZCHE": 150000000,
        "RZJME": -50000000,
    }
    monkeypatch.setattr(em, "_rows", lambda *args: [row])
    client = create_app(initialize_database=False).test_client()
    response = client.get("/api/research/series/margin?code=300750.SZ")
    assert [item["points"][0][1] for item in response.json["items"]] == [2, 0, -0.5]
    row["RZYE"] = 0
    assert client.get("/api/research/series/margin?code=300750.SZ").status_code == 502
    assert client.get("/api/research/series/flow?code=300750.SZ").status_code == 400


def test_trade_event_units_same_day_and_missing_values(monkeypatch):
    row = {
        "TRADE_DATE": "2025-01-03",
        "DEAL_PRICE": 18,
        "DEAL_VOLUME": 20000,
        "DEAL_AMT": 360000,
        "PREMIUM_RATIO": -0.1,
        "CHANGE_RATE_1DAYS": 0,
        "BUYER_NAME": "买",
        "SELLER_NAME": "卖",
        "BILLBOARD_BUY_AMT": 100000,
        "BILLBOARD_SELL_AMT": 120000,
        "BILLBOARD_NET_AMT": -20000,
        "D5_CLOSE_ADJCHRATE": -2.1,
    }
    monkeypatch.setattr(em, "_rows", lambda *args: [row, dict(row, PREMIUM_RATIO=None)])
    a, b = FundForge.research_series("block", "300750")["events"]
    assert a["price"] * a["volume"] == a["value"] == 360000
    assert a["premium"] == -10 and b["premium"] is None
    assert a["after1"] == 0 and a["after5"] is None
    assert (a["detail"], a["extra"]) == ("买", "卖")
    bill = FundForge.research_series("bill", "300750")["events"][0]
    assert bill["buy"] - bill["sell"] == bill["value"] == -20000
    assert bill["after5"] == -2.1 and bill["after1"] is None


def test_disclosure_dates_and_units(monkeypatch):
    row = {
        "NOTICE_DATE": "2025-05-10",
        "START_DATE": "2025-04-01 00:00:00",
        "END_DATE": None,
        "DIRECTION": "减持",
        "CHANGE_NUM": 12.3456,
        "AFTER_CHANGE_RATE": 0.0123,
        "TRADE_AVERAGE_PRICE": None,
        "AFTER_HOLDER_NUM": 0,
        "HOLD_RATIO": 0,
        "MARKET": "二级市场",
        "FREE_DATE": "2027-06-23",
        "CURRENT_FREE_SHARES": 12.3456,
        "LIFT_MARKET_CAP": 123.456,
        "TOTAL_RATIO": 0.001,
        "FREE_RATIO": 0.02,
        "BATCH_HOLDER_NUM": 5,
        "B20_ADJCHRATE": -2.5,
        "A20_ADJCHRATE": None,
    }
    monkeypatch.setattr(em, "_rows", lambda *args: [row])
    changes = FundForge.research_series("changes", "688981")["events"][0]
    assert changes["date"] == "2025-05-10" and changes["start"] == "2025-04-01"
    assert changes["end"] is None and changes["average_price"] is None
    assert changes["holding"] == changes["holding_pct"] == 0
    assert changes["extra"] == "减持" and changes["change_pct"] == 0.0123
    assert changes["method"] == "二级市场"
    unlock = FundForge.research_series("unlock", "688981")["events"][0]
    assert unlock["value"] == changes["value"] == 12.3456
    assert unlock["market_cap"] == 1234560 and unlock["holders"] == 5
    assert unlock["total_pct"] == 0.1 and unlock["float_pct"] == 2
    assert unlock["before20"] == -2.5 and unlock["after20"] is None
