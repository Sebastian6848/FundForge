"""Isolated shared workspace contracts."""

from unittest.mock import Mock

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from apps.api import dependencies
from apps.api.main import create_app
from fundforge import FundForge
from fundforge.core.errors import ServiceError
from fundforge.data.gateway import gateway
from fundforge.data.providers.eastmoney.fund import estimates
from fundforge.data.providers.eastmoney.market_data import pulse
from fundforge.infrastructure.database.models import Base


@pytest.fixture
def workspace(tmp_path, monkeypatch):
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
    assert result["total"] == 400 and result["profit"] == 160
    assert len(result["exposure"]) == 1
    assert result["exposure"][0]["value"] == 85
    assert [p["value"] for p in result["exposure"][0]["parts"]] == [50, 20, 15]
    for target in ("quote", "fund_estimate", "holdings"):
        monkeypatch.setattr(gateway, target, Mock(side_effect=ConnectionError))
    failed = sdk.analyze_ledger(1, True)
    assert failed["total"] == 240 and failed["positions"][1]["reported"] == 0
    assert all(r["source"] == "成本代替" for r in failed["positions"])


def test_mobile_estimate_identity_and_income(monkeypatch):
    monkeypatch.setattr(estimates, "fundgz", lambda code: None)
    monkeypatch.setattr(estimates, "eastmoney_nav", lambda *args: [])
    item = {"FCODE": "110022", "PDATE": "2026-01-05", "NAV": "2", "NAVCHGRT": "1.2", "GSZ": "2.1"}
    response = Mock()
    response.json.return_value = {"Datas": [item]}
    monkeypatch.setattr(estimates.requests, "get", lambda *a, **kw: response)
    assert gateway.fund_estimate("110022")["net_worth"] == "2"
    assert not gateway.fund_estimate("000001")
    item.update(NAVCHGRT="--")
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
