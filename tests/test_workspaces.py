"""Isolated shared workspace contracts."""

from unittest.mock import Mock

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from apps.api import dependencies
from apps.api.main import create_app
from fundforge import FundForge
from fundforge.core.errors import ServiceError
from fundforge.data.funds import estimates as fund_quotes
from fundforge.data.gateway import gateway
from fundforge.data.providers.eastmoney.fund import estimates
from fundforge.data.providers.eastmoney.market_data import pulse
from fundforge.infrastructure.database.models import Base


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    monkeypatch.setattr(fund_quotes, "sina_estimate", lambda code: None)
    engine = create_engine(f"sqlite:///{tmp_path / 'local.db'}")
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine)
    monkeypatch.setattr(dependencies, "SessionLocal", sessions)
    yield FundForge(sessions), create_app(initialize_database=False).test_client()
    engine.dispose()


def test_ledger_round_trip_and_conflicts(workspace):
    sdk, client = workspace
    cash = {"name": "现金", "kind": "cash", "units": 12.34}
    first = sdk.save_ledger("一", [cash])
    assert client.post("/api/ledgers", json={"name": "二", "positions": []}).status_code == 200
    assert client.get("/api/ledgers/1").json["total"] == 12.34
    assert sdk.analyze_ledger(2)["total"] == 0
    assert client.post("/api/ledgers", json=dict(first, name="新")).json["revision"] == 2
    assert client.post("/api/ledgers", json=first).status_code == 409
    response = client.get("/api/ledgers", headers={"Origin": "https://example.org"})
    assert response.json == sdk.list_ledgers()
    assert "Access-Control-Allow-Origin" not in response.headers
    assert response.headers["Cache-Control"] == "no-store"
    for positions in [
        [cash, cash],
        [dict(cash, units=-1)],
        [dict(cash, units=float("nan"))],
        [dict(cash, kind="stock", code="00001", cost=2)],
    ]:
        with pytest.raises(ServiceError, match="."):
            sdk.save_ledger("错误", positions)
    sdk.update_watchlist("create_group", {"name": "自选组"})
    assert sdk.watchlist()["groups"][0]["name"] == "自选组"


def test_stock_revaluation(workspace, monkeypatch):
    sdk, client = workspace
    stock = {"kind": "stock", "code": "600519", "units": 100, "cost": 18, "name": "股票"}
    book = sdk.save_ledger("盘中", [stock])
    quotes = [{"price": 21, "changePercent": 5}, {"price": 19, "prevClose": 20}]
    monkeypatch.setattr(gateway, "quote", lambda code: {"success": True, "data": quotes.pop(0), "source": "test"})
    for pct, value in [(5, 2100), (-5, 1900)]:
        result = client.get("/api/ledgers/1?penetrate=1").json
        assert result["positions"][0]["change_pct"] == pytest.approx(pct)
        assert result["total"] == result["exposure"][0]["value"] == value
        assert result["profit"] == value - 1800
    assert sdk.list_ledgers()["items"] == [book]


def test_ledger_exposure(workspace, monkeypatch):
    monkeypatch.setattr(gateway, "fund_session", lambda: "2026-04-02")
    sdk, client = workspace
    fund = {"kind": "fund", "code": "110022", "units": 100, "cost": 1, "name": "基金"}
    stock = {"kind": "stock", "code": "600519", "units": 2, "cost": 20, "name": "股票"}
    sdk.save_ledger("示例", [stock, fund, dict(fund, code="000001")])
    monkeypatch.setattr(
        gateway, "quote", lambda code: {"success": True, "data": {"price": 25}, "source": "test"}
    )
    monkeypatch.setattr(
        gateway,
        "fund_estimate",
        lambda code: {
            "estimate_value": "2",
            "nav_change": "-0.9",
            "estimate_time": "2026-04-02 13:00",
            "net_worth": 1.5,
            "net_worth_date": "2026-04-01" if code == "110022" else "2026-04-02",
        },
    )
    monkeypatch.setattr(
        gateway,
        "holdings",
        lambda *args, **kwargs: {
            "success": True,
            "report_date": "2026-03-31",
            "stock_codes": [{"code": "600519", "ratio": 10}, {"code": "600520", "ratio": None}],
        },
    )
    result = sdk.analyze_ledger(1, True)
    assert result == client.get("/api/ledgers/1?penetrate=1").json
    assert result["positions"][1]["change_pct"] == pytest.approx(100 / 3)
    assert result["positions"][2]["change_pct"] == -0.9
    assert result["total"] == 400 and result["profit"] == 160
    assert result["reported_equity_pct"] == 21.25
    assert result["concentration"]["hhi"] == pytest.approx(.125**2 + .5**2 + .375**2)
    assert len(result["exposure"]) == 1
    assert result["exposure"][0]["value"] == 85
    assert [p["value"] for p in result["exposure"][0]["parts"]] == [50, 20, 15]
    for target in ("quote", "fund_estimate", "holdings"):
        monkeypatch.setattr(gateway, target, Mock(side_effect=ConnectionError))
    failed = sdk.analyze_ledger(1, True)
    assert failed["total"] == 240 and failed["positions"][1]["reported"] == 0
    assert failed["concentration"] is None
    assert failed["valuation_quality"]["cost_fallback_count"] == 3
    assert all(r["source"] == "成本代替" for r in failed["positions"])
    assert all(r.get("change_pct") is None for r in failed["positions"])


def test_ledger_fund_published_change_replaces_estimate(workspace, monkeypatch):
    monkeypatch.setattr(gateway, "fund_session", lambda: "2026-01-05")
    sdk, _ = workspace
    sdk.save_ledger("示例", [{"kind": "fund", "code": "110022", "units": 100, "cost": 1, "name": "基金"}])
    quote = {
        "estimate_value": "1.9",
        "estimate_change": "-5",
        "estimate_time": "2026-01-05 14:00",
        "net_worth": "2",
        "net_worth_date": "2026-01-02",
    }
    monkeypatch.setattr(estimates, "fundgz", lambda code: quote)
    response = Mock()
    item = {"FCODE": "110022", "PDATE": "2026-01-02", "NAV": "2", "NAVCHGRT": "0"}
    response.json.return_value = {"Datas": [item]}
    monkeypatch.setattr(estimates.requests, "get", lambda *a, **kw: response)
    monkeypatch.setattr(estimates, "eastmoney_nav", lambda *args: [])
    before = sdk.analyze_ledger(1)["positions"][0]
    assert before["value"] == 190 and before["change_pct"] == pytest.approx(-5)
    item.update(PDATE="2026-01-05")
    after = sdk.analyze_ledger(1)["positions"][0]
    assert after["value"] == 200 and after["change_pct"] == 0
    item.pop("NAVCHGRT")
    # Never pair a published NAV with an intraday percentage.
    assert sdk.analyze_ledger(1)["positions"][0]["change_pct"] is None
    quote.update(estimate_time="2026-01-02 14:00")
    assert sdk.analyze_ledger(1)["positions"][0]["change_pct"] is None


def test_ledger_current_session_only(workspace, monkeypatch):
    sdk, _ = workspace
    sdk.save_ledger("示例", [{"kind": "fund", "code": "110022", "units": 100, "cost": 1, "name": "基金"}])
    session = gateway.fund_session()
    old = {
        "net_worth": 2, "net_worth_date": "2025-01-02", "nav_change": 3,
        "estimate_time": "2025-01-03 14:00", "estimate_value": 2.1, "estimate_change": 5,
    }
    monkeypatch.setattr(fund_quotes, "ledger_estimate", lambda code: old.copy())
    monkeypatch.setattr(fund_quotes, "sina_estimate", Mock(side_effect=TimeoutError))
    stale = sdk.analyze_ledger(1)["positions"][0]
    assert stale["change_pct"] is None and stale["price"] == 2
    current = dict(old, estimate_time=session + " 11:30", estimate_value=2.04, estimate_change=2)
    monkeypatch.setattr(fund_quotes, "sina_estimate", lambda code: current)
    row = sdk.analyze_ledger(1)["positions"][0]
    assert row["estimated"] and row["change_pct"] == 2 and row["value"] == 204
    old.update(net_worth_date=session, nav_change=0)
    row = sdk.analyze_ledger(1)["positions"][0]
    assert not row.get("estimated") and row["change_pct"] == 0 and row["price"] == 2


def test_mobile_estimate_identity_and_income(monkeypatch):
    monkeypatch.setattr(fund_quotes, "sina_estimate", lambda code: None)
    monkeypatch.setattr(estimates, "fundgz", lambda code: None)
    monkeypatch.setattr(estimates, "eastmoney_nav", lambda *args: [])
    item = {"FCODE": "110022", "PDATE": "2026-01-05", "NAV": "2", "NAVCHGRT": "1.2", "GSZ": "2.1"}
    response = Mock()
    response.json.return_value = {"Datas": [item]}
    monkeypatch.setattr(estimates.requests, "get", lambda *a, **kw: response)
    assert gateway.fund_estimate("110022")["net_worth"] == "2"
    assert gateway.fund_estimate("110022")["nav_change"] == 1.2
    assert not gateway.fund_estimate("000001")
    item.update(NAVCHGRT="--")
    assert not gateway.fund_estimate("110022")
    item.update(GZTIME="2026-01-06 14:00", GSZZL="5.00%")
    assert gateway.fund_estimate("110022")["estimate_change"] == "5.00%"
    item.update(SHORTNAME="货币基金")
    assert not gateway.fund_estimate("110022")


def test_pulse_missing_is_not_zero(workspace, monkeypatch):
    sdk, client = workspace

    def fake(url, **kwargs):
        if url.endswith("getAllStockChanges"):
            kind = kwargs["params"]["type"]
            if kind == "8201":
                return {"data": None}
            return {"data": {"allstock": [{"c": "000001", "n": "样例", "tm": 93102, "t": kind}]}}
        if url.endswith("getTopicDTPool"):
            return {"data": None}
        return {
            "data": {
                "pool": [
                    {
                        "c": "000001",
                        "n": "样例",
                        "hybk": "银行",
                        "zdp": 10,
                        "lbc": 3,
                        "lbt": 94101,
                        "zbc": 2,
                        "fbt": 93105,
                    }
                ]
            }
        }

    monkeypatch.setattr(pulse, "get_json", fake)
    board = sdk.market_pulse()
    assert len(board["items"]) == 5
    assert len(board["events"]) == 3 and board["missing_events"] == ["火箭发射"]
    assert board["events"][0]["time"] == "09:31:02"
    assert board["pools"]["up"][0]["streak"] == 3
    assert board["pools"]["up"][0]["limit_time"] == "09:41:01"
    assert board["pools"]["broken"][0]["limit_time"] == "09:31:05"
    assert board["pools"]["broken"][0]["opens"] == 2
    assert board["rotation"][0]["counts"] == [1] * 5
    assert board["items"][-1]["seal_rate"] == 0.5
    assert board["pools"]["down"] is None and board["items"][-1]["down"] is None
    assert client.get("/api/research/pulse").json["items"] == board["items"]
    monkeypatch.setattr(pulse, "get_json", lambda *a, **kw: {"data": {"pool": []}})
    board = sdk.market_pulse()
    assert board["items"][-1]["up"] == 0 and board["items"][-1]["seal_rate"] is None
    assert board["events"] is None


def test_peer_comparison_rejects_mixed_types_and_aligns_dates(workspace, monkeypatch):
    sdk, client = workspace
    labels = {"000001": "股票型", "000002": "债券型-混合二级"}
    monkeypatch.setattr(gateway, "search", lambda code: [{"CODE": code, "TYPE": labels[code]}])
    history = Mock()
    monkeypatch.setattr(gateway, "nav_history", history)
    url = "/api/fund/comparison?codes=000001,000002"
    assert client.get(url).status_code == 400
    labels.update({"000001": "指数型-股票", "000002": "指数型-固收"})
    assert client.get(url).status_code == 400
    labels["000002"] = ""
    assert client.get(url).status_code == 400
    labels["000002"] = "指数型-股票"
    assert client.get(url + "&validate=1").json["category"] == "zs"
    history.assert_not_called()

    def nav(code, *args, **kwargs):
        values = [1, 2, 3, 2.4, 5] if code == "000001" else [None, 1, 0.9, 1.2, None]
        rows = [{"date": f"2026-01-0{i}", "net_worth": value} for i, value in enumerate(values, 1)]
        return {"success": True, "data": rows}

    history.side_effect = nav
    report = client.get(url).json
    assert report == sdk.compare_peers(list(labels))
    assert report["dates"] == ["2026-01-02", "2026-01-03", "2026-01-04"]
    assert report["series"][0]["gains"] == [0, 50, 20]
    assert report["series"][0]["drawdown"] == -20
    assert report["series"][1]["drawdowns"] == [0, -10, 0]
    assert client.get(url + "&period=invalid").status_code == 400


def test_peer_disclosures_require_same_period_and_known_weights(workspace, monkeypatch):
    sdk, client = workspace
    codes = ["000001", "000002", "000003"]
    monkeypatch.setattr(gateway, "search", lambda code: [{"CODE": code, "TYPE": "股票型"}])

    def detail(code):
        i = codes.index(code)
        return {"fees_pct": {"management": 1.2, "sales_service": 0, "custody": None},
                "portfolio": {
                    "report_date": "2026-06-30" if i < 2 else "2026-03-31",
                    "industry_weights": [{"name": "金融业", "ratio": 8.2}],
                    "allocation": {"net_assets_100m_cny": 3.5},
                    "stock_codes": [{"code": "600000", "ratio": 8 - i},
                                    {"code": "600001", "ratio": 2 + i},
                                    {"code": code, "ratio": 1}],
                }}

    monkeypatch.setattr(gateway, "fetch_detail", detail)
    url = "/api/fund/comparison?codes=" + ",".join(codes) + "&disclosures=1"
    report = client.get(url).json
    assert report == sdk.compare_peers(codes, disclosures=True)
    first = report["profiles"][0]
    assert first["assets"] == {"2026-06-30": 3.5}
    assert first["industries"] == {"金融业": 8.2}
    assert first["fees"] == {"management": 1.2, "sales_service": 0}
    assert [p["weight"] for p in report["pairs"]] == [9, None, None]
    assert len(report["pairs"][0]["shared"]) == 2

    def partial(code):
        data = detail(code)
        if code == codes[1]:
            data["portfolio"]["stock_codes"][0]["ratio_available"] = False
        if code == codes[2]:
            raise TimeoutError
        return data

    monkeypatch.setattr(gateway, "fetch_detail", partial)
    report = client.get(url).json
    assert report["pairs"][0]["weight"] is None
    assert report["profiles"][2]["missing"]


def test_peer_risk_and_top_ten():
    from fundforge.analytics.comparison import compare_disclosures, disclosure, interval_risk

    assert interval_risk([1, 2])["volatility"] is None
    assert interval_risk([1] * 11) == {"volatility": 0, "downside": 0, "sharpe": None}
    risk = interval_risk([1, 1.1] * 5 + [1])
    assert risk["volatility"] == pytest.approx(151.53, abs=0.01)
    assert risk["downside"] == pytest.approx(102.05, abs=0.01)
    assert risk["sharpe"] == 0.74
    rows = [{"code": str(i), "ratio": i} for i in range(11)]
    pf = {"report_date": "2026-06-30", "stock_codes": rows}
    a = disclosure("a", {"portfolio": pf})
    b = disclosure("b", {"portfolio": dict(pf, stock_codes=rows[:1])})
    assert len(a["stocks"]) == 10
    assert compare_disclosures([a, b])["pairs"][0]["weight"] == 0


def test_shared_quote_publication_and_ledger_profit(workspace, monkeypatch):
    sdk, client = workspace
    sdk.save_ledger("示例", [{"kind": "fund", "code": "014855", "units": 1000, "cost": 2, "name": "基金"}])
    monkeypatch.setattr(gateway, "fund_session", lambda: "2026-01-05")
    monkeypatch.setattr(fund_quotes, "fund_session", gateway.fund_session)
    mobile = {
        "net_worth": "2.3629",
        "net_worth_date": "2026-01-02",
        "nav_change": 0.6,
        "estimate_value": "2.3927",
        "estimate_change": "1.27%",
        "estimate_time": "2026-01-05 15:00",
    }
    monkeypatch.setattr(estimates, "_mobile_quote", lambda code: mobile)
    monkeypatch.setattr(estimates, "fundgz", lambda code: None)
    history = [{"date": "2026-01-02", "nav": "2.3629"}]
    monkeypatch.setattr(estimates, "eastmoney_nav", lambda *args: history)

    def check():
        quote = client.get("/api/fund/014855/quote").json
        row = sdk.analyze_ledger(1)["positions"][0]
        assert row["fund_quote"] == quote
        assert row["price"] == quote["price"] and row["change_pct"] == quote["change_pct"]
        return row

    before = check()
    assert before["estimated"] and before["change_pct"] == 1.27 and before["daily_profit"] == 29.8
    history.append({"date": "2026-01-05", "nav": "2.3856", "dailyReturn": "0.96"})
    after = check()
    assert not after["estimated"] and after["change_pct"] == 0.96
    assert after["value"] == 2385.6 and after["profit"] == 385.6 and after["daily_profit"] == 22.7


def test_quote_prefers_new_publication_over_current_estimate(monkeypatch):
    monkeypatch.setattr(fund_quotes, "fund_session", lambda: "2026-01-05")
    monkeypatch.setattr(
        fund_quotes,
        "ledger_estimate",
        lambda code: {
            "net_worth": 2,
            "net_worth_date": "2026-01-02",
            "previous_nav": 1.8,
            "estimate_value": 2.1,
            "estimate_time": "2026-01-05 10:00",
            "estimate_change": 5,
        },
    )
    other = {
        "net_worth": 2,
        "net_worth_date": "2026-01-02",
        "estimate_value": 2.2,
        "estimate_time": "2026-01-05 11:00",
        "estimate_change": 10,
    }
    monkeypatch.setattr(fund_quotes, "sina_estimate", lambda code: other)
    quote = gateway.fund_quote("014855", "2026-01-05")
    assert quote["source"] == "天天基金估算" and quote["price"] == 2.1
    other.update(net_worth=2.04, net_worth_date="2026-01-05")
    quote = gateway.fund_quote("014855", "2026-01-05")
    assert quote["source"] == "新浪净值" and quote["previous_nav"] == 2
    assert quote["change_pct"] == pytest.approx(2)
