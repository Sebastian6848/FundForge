"""Offline tests for the book journal, actual holdings and dated returns."""

from unittest.mock import Mock

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from apps.api import dependencies
from apps.api.main import create_app
from fundforge import FundForge
from fundforge.core.errors import ServiceError
from fundforge.data.gateway import gateway
from fundforge.infrastructure.database.models import Base
from fundforge.portfolio.account import performance

DAYS = ["2025-01-02", "2025-01-03", "2025-01-06", "2025-01-07"]
BUY = {"type": "buy", "fundCode": "000001", "nav": 1, "amount": 100, "tradeDate": DAYS[0], "id": "a"}
CASH = {"type": "deposit", "kind": "cash", "fundName": "现金", "amount": 200, "tradeDate": DAYS[0], "id": "c"}
FUND = {"kind": "fund", "code": "000001", "name": "基金", "units": 100, "cost": 1}


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'book.db'}")
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, autoflush=False)
    monkeypatch.setattr(dependencies, "SessionLocal", sessions)
    monkeypatch.setattr(performance, "today", lambda: DAYS[-1])
    monkeypatch.setattr(
        gateway,
        "nav_history",
        Mock(
            return_value={
                "source": "test",
                "data": [{"date": d, "net_worth": p} for d, p in zip(DAYS, [1, 1.1, 0.99, 1], strict=True)],
            }
        ),
    )
    yield FundForge(sessions), create_app(initialize_database=False).test_client()
    engine.dispose()


def test_xirr_reference():
    result = FundForge.calculate_xirr(
        [
            {"date": d, "amount": v}
            for d, v in [
                ("2008-01-01", -10000),
                ("2008-03-01", 2750),
                ("2008-10-30", 4250),
                ("2009-02-15", 3250),
                ("2009-04-01", 2750),
            ]
        ]
    )
    assert result["xirr"] == pytest.approx(37.3362535)
    flows = [{"date": str(2021 + i) + "-01-01", "amount": x} for i, x in enumerate([-100, 230, -132])]
    assert FundForge.calculate_xirr(flows)["xirr"] is None
    assert FundForge.calculate_xirr(flows[:1])["xirr"] is None
    assert FundForge.calculate_xirr([flows[0], dict(flows[1], amount=80)])["xirr"] == pytest.approx(-20)


def test_twr_cash_and_zero_reentry():
    sample = [
        {"date": day, "value": value, "flow": flow}
        for day, value, flow in zip(DAYS, [100, 210, 0, 80], [0, 100, -189, 80], strict=True)
    ]
    result = FundForge.calculate_twr(sample)
    assert result["twr"] == pytest.approx(-1)
    assert result["profit"] == -11
    assert result["series"][-1]["nav"] == pytest.approx(0.99)
    with pytest.raises(ValueError):
        FundForge.calculate_twr(sample[::-1])


def test_import_once_atomic_and_cancel(workspace):
    sdk, client = workspace
    sdk.save_ledger("一", [FUND])
    sdk.save_ledger("二", [])
    order = dict(BUY, id="p", status="pending", nav=0)
    batch = {"revision": 1, "action": "migrate", "entries": [BUY, order]}
    path = "/api/ledgers/1/transactions"
    result = client.post(path, json=batch)
    assert result.status_code == 200
    assert result.json["book"]["positions"] == [FUND]
    assert client.post(path, json=batch).status_code == 409
    assert client.post(path, json=dict(batch, revision=2)).json == result.json
    assert client.get(path).headers["Cache-Control"] == "no-store"
    assert sdk.get_transactions(2)["transactions"] == []
    conflict = dict(batch, revision=2, entries=[dict(BUY, id="extra"), dict(BUY, amount=10)])
    assert client.post(path, json=conflict).status_code == 409
    assert sdk.get_transactions(1) == result.json
    cancelled = sdk.record_transaction(1, 2, {"id": "p"}, "cancel")
    assert client.post(path, json=dict(batch, revision=3)).json == cancelled
    assert next(r for r in cancelled["transactions"] if r["id"] == "p")["status"] == "cancelled"


def test_settlement_and_rollback(workspace):
    sdk, _ = workspace
    sdk.save_ledger("一", [])
    sdk.record_transaction(1, 1, dict(BUY, status="pending"))
    assert not sdk.get_transactions(1)["book"]["positions"]
    with pytest.raises(ServiceError):
        sdk.record_transaction(1, 2, dict(BUY, tradeDate=DAYS[1]), "settle")
    state = sdk.record_transaction(1, 2, dict(BUY, nav=2), "settle")
    assert state["book"]["positions"][0]["units"] == 50
    with pytest.raises(ServiceError):
        sdk.record_transaction(1, 3, BUY, "settle")
    with pytest.raises(ServiceError):
        sdk.record_transaction(1, 3, dict(BUY, id="b", cashAccount="不足"))
    assert sdk.get_transactions(1) == state


def test_historical_positions_and_closed_fund(workspace):
    sdk, client = workspace
    sdk.save_ledger("一", [])
    sdk.record_transaction(1, 1, BUY)
    sdk.record_transaction(1, 2, dict(BUY, id="b", amount=110, nav=1.1, tradeDate=DAYS[1]))
    sale = dict(BUY, id="s", type="sell", tradeDate=DAYS[2], share=200, amount=198, nav=0.99, fee=1)
    sdk.record_transaction(1, 3, sale)
    assert not sdk.get_transactions(1)["book"]["positions"]
    result = client.get("/api/ledgers/1/performance").json
    assert result["as_of"] == DAYS[2]
    assert result["profit"] == -13
    assert result["contributions"][0]["ending_value"] == 0
    assert result["contributions"][0]["risk_share"] == pytest.approx(100)
    assert result["contributions"][0]["profit"] == pytest.approx(-13)
    assert result["twr"] == pytest.approx(-1.5)
    assert result["risk"]["max_drawdown"] == pytest.approx((197 / 220 - 1) * 100)
    assert result["tail"]["var"] == pytest.approx((1 - 197 / 220) * 100)
    assert sdk.analyze_portfolio_performance(1, refresh=False)["cached"]
    assert gateway.nav_history.call_count == 1


def test_internal_trades_and_cash_income(workspace, monkeypatch):
    sdk, _ = workspace
    sdk.save_ledger("一", [])
    sdk.record_transaction(1, 1, CASH)
    sdk.record_transaction(1, 2, dict(BUY, cashAccount="现金", fee=1))
    sdk.record_transaction(
        1, 3, dict(BUY, kind="stock", nav=10, amount=50, id="s", cashAccount="现金", tradeDate=DAYS[1])
    )
    sdk.record_transaction(1, 4, dict(CASH, type="dividend", amount=5, id="d", tradeDate=DAYS[2]))
    monkeypatch.setattr(
        gateway, "kline", Mock(return_value={"data": [{"date": d, "close": 10} for d in DAYS]})
    )
    result = sdk.analyze_portfolio_performance(1)
    assert gateway.kline.call_args.kwargs["adjust"] == "none"
    assert [p["flow"] for p in result["series"]] == [200, 0, 0, 0]
    assert [p["value"] for p in result["series"]] == pytest.approx([199, 209, 203, 204])
    assert result["twr"] == pytest.approx(2)
    assert result["profit"] == 4
    rows = result["contributions"]
    assert {r["asset"]: r["profit"] for r in rows} == pytest.approx(
        {"stock:000001": 0, "cash:现金": 5, "fund:000001": -1}
    )
    assert sum(r["risk_share"] for r in rows) == pytest.approx(100)
    assert sum(r["volatility_component"] for r in rows) == pytest.approx(result["risk"]["volatility"])
    assert sdk.get_transactions(1)["book"]["positions"][1]["cost"] == 1.01


def test_confirm_opening_and_cash_edit(workspace):
    sdk, _ = workspace
    sdk.save_ledger("一", [{"kind": "cash", "name": "钱包", "units": 10}])
    assert sdk.analyze_portfolio_performance(1)["status"] == "opening_required"
    assert sdk.analyze_portfolio_performance(1, DAYS[0])["profit"] == 0
    sdk.save_ledger("一", [{"kind": "cash", "name": "钱包", "units": 12}], 1, 1)
    assert sdk.get_transactions(1)["transactions"][0]["changes"] == {"cash:钱包": 2}
    assert sdk.analyze_portfolio_performance(1, DAYS[0])["profit"] == 0


def test_missing_flow_day_and_conflicting_revisions(workspace):
    sdk, client = workspace
    sdk.save_ledger("一", [])
    sdk.record_transaction(1, 1, BUY)
    gateway.nav_history.return_value = {"data": []}
    assert client.get("/api/ledgers/1/performance").status_code == 400

    def concurrent(*args, **kwargs):
        sdk.record_transaction(1, 2, CASH)
        return {"data": [{"date": DAYS[0], "net_worth": 1}]}

    gateway.nav_history.side_effect = concurrent
    assert client.get("/api/ledgers/1/performance").status_code == 409


def test_cannot_spend_future_cash_or_rewrite_earlier_cost(workspace):
    sdk, _ = workspace
    sdk.save_ledger("一", [])
    before = sdk.record_transaction(1, 1, dict(CASH, tradeDate=DAYS[1]))
    with pytest.raises(ServiceError):
        sdk.record_transaction(1, 2, dict(BUY, cashAccount="现金"))
    assert sdk.get_transactions(1) == before
    sdk.record_transaction(1, 2, dict(BUY, tradeDate=DAYS[1]))
    with pytest.raises(ServiceError):
        sdk.record_transaction(1, 3, dict(BUY, id="s", type="sell", share=100))


def test_restore_failure_keeps_original_data(workspace):
    sdk, _ = workspace
    sdk.save_ledger("一", [])
    before = sdk.record_transaction(1, 1, BUY)
    with pytest.raises(ServiceError):
        sdk.write_transactions(1, 2, "restore", [dict(BUY, nav=0)], [])
    assert sdk.get_transactions(1) == before
    restored = sdk.write_transactions(1, 2, "restore", [dict(BUY, nav=2)], [dict(FUND, units=50, cost=2)])
    assert restored["transactions"][0]["share"] == 50
    assert restored["book"]["positions"][0]["units"] == 50
