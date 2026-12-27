import json
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import Mock

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from apps.api import dependencies
from apps.api.main import create_app
from fundforge import FundForge
from fundforge.core.errors import ServiceError
from fundforge.data import gateway
from fundforge.data.pipelines import valuation
from fundforge.infrastructure.database.models import Base, DataFetchTask, FundTrend
from fundforge.screening.rules import check_4433_rule

FIXTURES = Path(__file__).parent / 'fixtures'


@pytest.fixture
def sessions(monkeypatch):
    monkeypatch.setenv('FUND_DEFAULT_SOURCE','legacy')
    engine = create_engine('sqlite://')
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False)
    monkeypatch.setattr(dependencies, 'SessionLocal', factory)
    monkeypatch.setattr(valuation, '_latest_official_nav', lambda code: None)
    yield factory
    engine.dispose()


@pytest.fixture
def client(sessions):
    app = create_app(initialize_database=False)
    app.testing = True
    return app.test_client()


def test_api_contract(client, sessions):
    routes = sorted(
        ','.join(sorted(rule.methods - {'HEAD', 'OPTIONS'})) + ' ' + rule.rule
        for rule in client.application.url_map.iter_rules()
    )
    assert routes == sorted((FIXTURES / 'routes.txt').read_text().splitlines())
    baseline = json.loads((FIXTURES / 'responses.json').read_text())
    with sessions() as db:
        db.add(FundTrend(fund_code='000001', net_worth_trend_json=json.dumps(baseline['points'])))
        db.commit()
    for path, (body, status, expected) in baseline['responses'].items():
        response = client.get(path) if body is None else client.post(path, json=body)
        assert response.status_code == status, path
        assert response.get_json() == expected, path


def test_watchlist_group_lifecycle(client):
    url = '/api/watchlist/groups'
    created = client.post(url, json={'name': '观察'})
    assert created.status_code == 201
    group_url = f"{url}/{created.json['group']['id']}"
    assert client.put(group_url, json={'name': '组合'}).status_code == 200
    assert client.get(url).json['data'][0]['name'] == '组合'
    assert client.delete(group_url).status_code == 200
    assert client.delete(group_url).status_code == 404


def test_research_reads_do_not_start_rebuilds(client, sessions, monkeypatch):
    monkeypatch.setattr('fundforge.application.research._build_research_etf_tracking', lambda db, limit: {})
    for name in ('industry-performance', 'dashboard'):
        assert client.get('/api/research/' + name).status_code == 200
    with sessions() as db:
        assert db.query(DataFetchTask).count() == 0


def sample(code):
    return {
        'basic_info': {'fund_code': code, 'fund_name': '示例' + code, 'fund_type': '混合型'},
        'net_worth_trend': [
            {'date': (date(2024, 1, 1) + timedelta(days=i)).isoformat(), 'net_worth': 0.8 if i == 15 else 1.0}
            for i in range(40)
        ],
    }


def test_sdk_import_does_not_load_web():
    subprocess.run(
        [
            sys.executable,
            '-c',
            'import sys; from fundforge import FundForge; assert "flask" not in sys.modules',
        ],
        cwd=FIXTURES.parents[1] / "src",
        check=True,
    )


def test_sdk_pipeline_without_web(sessions, monkeypatch):
    monkeypatch.setattr(gateway.fund_api, 'get_fund_data', sample)
    ff = FundForge(sessions)
    for code in ('000001', '000002'):
        ff.get_detail(code, source='legacy')
    selected = ff.screen(filters={'fund_types': ['混合型']})
    assert selected['total'] == 2
    compared = ff.compare(row['fund_code'] for row in selected['data'])
    assert set(compared) == {'000001', '000002'}
    points = compared['000001']['net_worth_trend']
    assert ff.risk_metrics(points, as_of=date(2024, 2, 9))['max_drawdown_1y'] == 20
    result = ff.backtest('000001', '2024-01-01', '2024-02-09', params={'amount': 1000})
    assert result['metrics']['buy_count'] == 2


def test_snapshot_matches_displayed_detail(client, sessions, monkeypatch):
    upstream = Mock(return_value=dict(sample('000001'), _data_source={'mode': 'data_service'}))
    monkeypatch.setattr(gateway, '_get_fund_detail_from_data_service', upstream)
    detail = client.get('/api/fund/000001?source=data_service').json
    snapshot = detail['_snapshot']['id']
    sdk = FundForge(sessions)
    assert sdk.snapshot("000001", snapshot) == detail
    with pytest.raises(ServiceError) as error:
        sdk.snapshot("000002", snapshot)
    assert error.value.status == 409
    upstream.assert_called_once()


def test_auto_records_quality_failure(client, monkeypatch):
    monkeypatch.setattr(gateway, '_get_fund_detail_from_data_service', lambda code: {})
    monkeypatch.setattr(gateway.fund_api, 'get_fund_data', sample)
    detail = client.get('/api/fund/000001?source=auto').json
    assert detail['_snapshot']['provider'] == 'legacy'
    assert 'basic_info.fund_name missing' in detail['_data_source']['quality_issues']


def test_4433_legacy_boundaries():
    assert check_4433_rule(25, None, 25, None, 33.33, 33.33)
    assert not check_4433_rule(25, 25.01, 25, None, 33.33, 33.33)
    assert not check_4433_rule(25, 25, 25, None, 33.34, 33.33)
    assert not check_4433_rule(None, 25, 25, None, 30, 30)


def test_backtest_uses_pinned_data(sessions, monkeypatch):
    monkeypatch.setattr(gateway.fund_api, 'get_fund_data', sample)
    ff = FundForge(sessions)
    detail = ff.get_detail('000001', source='legacy')
    with sessions() as db:
        db.query(FundTrend).delete()
        db.commit()
    result = ff.backtest(
        '000001', '2024-01-01', '2024-02-09', snapshot_id=detail['_snapshot']['id'], params={'amount': 1000}
    )
    assert result['metrics']['buy_count'] == 2


def test_init_preserves_nav_history(tmp_path, monkeypatch):
    from fundforge.infrastructure.database import session as database
    from fundforge.infrastructure.database.models import FundNavHistory

    engine = create_engine('sqlite://')
    monkeypatch.setattr(database, 'engine', engine)
    monkeypatch.setattr(database, 'ensure_storage', lambda: None)
    database.init_db()
    with sessionmaker(bind=engine)() as db:
        db.add(FundNavHistory(fund_code='000001', trade_date='2024-01-01', nav=1))
        db.commit()
        database.init_db()
        assert db.query(FundNavHistory).one().nav == 1


def test_as_of_excludes_later_nav():
    points = sample('000001')['net_worth_trend']
    points[-1]['net_worth'] = 0.1
    assert FundForge.risk_metrics(points, as_of=date(2024, 2, 8))['max_drawdown_all'] == 20
    assert FundForge.risk_metrics(points, as_of=date(2024, 2, 9))['max_drawdown_all'] == 90


def test_expired_snapshot_never_refetches(client, sessions, monkeypatch):
    from datetime import datetime

    from fundforge.infrastructure.database.models import FundDetailSnapshot

    monkeypatch.setattr(gateway.fund_api, 'get_fund_data', sample)
    detail = client.get('/api/fund/000001?source=legacy').json
    with sessions() as db:
        db.query(FundDetailSnapshot).one().created_at = datetime(2000, 1, 1)
        db.commit()
    with pytest.raises(ServiceError) as error:
        FundForge(sessions).snapshot("000001", detail["_snapshot"]["id"])
    assert error.value.status == 409


def test_screening_routes(client):
    for path in ('status', 'progress', 'strategies', 'stock-industry/status', 'industry-tags'):
        assert client.get('/api/screening/' + path).status_code == 200
    assert client.post('/api/screening/available-types', json={}).status_code == 200
    assert client.get('/api/screening/fund/000001').status_code == 404


def test_queue_consumer_and_duplicate_requests(client, sessions):
    from apps.worker.main import run_once

    path = '/api/screening/'
    assert client.post(path + 'fill-risk').status_code == 200
    assert client.post(path + 'update', json={}).status_code == 409
    assert client.get(path + 'progress').json['status'] == 'queued'
    assert run_once(sessions)
    assert client.get(path + 'progress').json['status'] == 'finished'
    assert not run_once(sessions)
    assert client.post(path + 'fill-risk').status_code == 200
    assert client.post(path + 'stop').status_code == 200
    assert not run_once(sessions)


def test_industry_rebuild_is_independent_and_deduplicated(client):
    assert client.post('/api/screening/fill-risk').status_code == 200
    url = '/api/research/rebuild-industry-performance'
    assert client.post(url).json['accepted']
    assert client.post(url).json['already_running']


def test_recovery_and_stop_reject_outdated_writes(sessions):
    from datetime import datetime

    from fundforge.jobs.state import TaskInterrupted, _set_screening_progress, claim, enqueue, stop_screening

    with sessions() as first, sessions() as second:
        task, _ = enqueue(first, 'fill_risk')
        task_id = task.id
        assert claim(first)
        assert not claim(second)
        task.updated_time = datetime.now() - timedelta(hours=2)
        first.commit()
        assert claim(second) == (task_id, 'fill_risk', {})
        with pytest.raises(TaskInterrupted):
            _set_screening_progress(first, task_id, status='finished')
        stop_screening(first)
        with pytest.raises(TaskInterrupted):
            _set_screening_progress(second, task_id, status='finished')
        assert second.get(DataFetchTask, task_id).status == 'stopped'


def test_nav_normalization():
    from fundforge.core.nav import NavPoint, normalize_nav_points

    assert normalize_nav_points(
        [
            None,
            {'date': '2023-02-29', 'nav': 2},
            {'date': '2024/01/01', 'nav': 1},
            {'date': '20240101', 'net_worth': '1.2'},
            {'date': '20240102', 'nav': float('inf')},
            {'date': '20240103', 'nav': 0},
        ]
    ) == [NavPoint('2024-01-01', 1.2)]


def test_explicit_bridge_failure_is_json(client, monkeypatch):
    from fundforge.data.providers.data_bridge.client import DataServiceError

    upstream = Mock(side_effect=DataServiceError('unavailable', status_code=503))
    monkeypatch.setattr(gateway, "_get_fund_detail_from_data_service", upstream)
    response = client.get("/api/fund/000001?source=data_service")
    assert response.status_code == 503
    assert response.json["error"] == "unavailable"


@pytest.mark.parametrize("now", ["2026-12-26 12:00", "2026-12-27 12:00", "2026-12-28 09:29"])
def test_sector_rank_before_open_and_weekends(client, monkeypatch, tmp_path, now):
    from datetime import datetime

    from fundforge.data.markets import market as overview
    from fundforge.data.markets import sectors as service

    clock = Mock()
    clock.now.return_value = datetime.fromisoformat(now)
    monkeypatch.setattr(service, "datetime", clock)
    from fundforge.data.cache import sectors as sector_cache
    monkeypatch.setattr(sector_cache, "SECTOR_RANK_CACHE", tmp_path / "sector_rank.json")
    provider = service.MarketDataService()
    monkeypatch.setattr(
        provider,
        "_get_boards_akshare",
        lambda size: [{"name": "测试板块", "changePercent": 2.5, "mainNetInflow": 150000000}],
    )
    monkeypatch.setattr(overview, "get_market_data_service", lambda: provider)
    result = client.get("/api/market/sectors").json
    assert result["data_date"] == "2026-12-25"
    assert result["data"][0]["raw_main_inflow"] == 1.5


def test_etf_outage_does_not_retry_on_every_read(sessions, monkeypatch):
    from fundforge.market import etf

    source = Mock(side_effect=RuntimeError('offline'))
    monkeypatch.setattr(etf, '_refresh_etf_tracking_from_akshare', source)
    monkeypatch.setattr(etf, '_retry_after', 0)
    with sessions() as db:
        assert etf._refresh_quotes(db)
        assert etf._refresh_quotes(db)
        source.assert_called_once()


def test_pinned_nav_shared_by_sdk_and_http(client, sessions, monkeypatch):
    monkeypatch.setattr(gateway.fund_api, "get_fund_data", sample)
    sdk = FundForge(sessions)
    snapshot = sdk.get_detail("000001")["_snapshot"]["id"]
    monkeypatch.setattr(gateway.nav, "bridge_nav", lambda *_: pytest.fail("unexpected network"))
    result = sdk.nav_history("000001", "20240102", "20240104", snapshot)
    response = client.get(
        "/api/fund/000001/nav-history",
        query_string={
            "snapshot_id": snapshot,
            "startDate": "2024-01-02",
            "endDate": "20240104",
        },
    )
    assert response.json["source"] == result["source"] == "snapshot"
    assert response.json["data"] == result["data"]
    assert len(result["data"]) == 3
    assert client.get("/api/fund/000002/nav-history?snapshot_id=" + snapshot).status_code == 409
