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
from fundforge.data.funds import detail_sources, nav
from fundforge.data.pipelines import valuation
from fundforge.infrastructure.database.models import Base, FundTrend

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


def test_research_reads_do_not_open_database(client, monkeypatch):
    monkeypatch.setattr(FundForge.data, 'rankings', lambda *a, **kw: {'source': None, 'data': []})
    monkeypatch.setattr(FundForge.data, 'etf_quotes', lambda limit: [])
    monkeypatch.setattr(dependencies, 'SessionLocal', lambda: pytest.fail('unexpected database read'))
    for name in ('industry-performance', 'dashboard'):
        assert client.get('/api/research/' + name).status_code == 200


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
    monkeypatch.setattr(detail_sources.fund_api, 'get_fund_data', sample)
    ff = FundForge(sessions)
    for code in ('000001', '000002'):
        ff.get_detail(code, source='legacy')
    compared = ff.compare(['000001', '000002'])
    assert set(compared) == {'000001', '000002'}
    points = compared['000001']['net_worth_trend']
    assert ff.risk_metrics(points, as_of=date(2024, 2, 9))['max_drawdown_1y'] == 20
    result = ff.backtest('000001', '2024-01-01', '2024-02-09', params={'amount': 1000})
    assert result['metrics']['buy_count'] == 2


def test_snapshot_matches_displayed_detail(client, sessions, monkeypatch):
    upstream = Mock(return_value=dict(sample('000001'), _data_source={'mode': 'data_service'}))
    monkeypatch.setattr(detail_sources, 'bridge_detail', upstream)
    detail = client.get('/api/fund/000001?source=data_service').json
    snapshot = detail['_snapshot']['id']
    sdk = FundForge(sessions)
    assert sdk.snapshot("000001", snapshot) == detail
    with pytest.raises(ServiceError) as error:
        sdk.snapshot("000002", snapshot)
    assert error.value.status == 409
    upstream.assert_called_once()


def test_auto_records_quality_failure(client, monkeypatch):
    monkeypatch.setattr(detail_sources, 'bridge_detail', lambda code: {})
    monkeypatch.setattr(detail_sources.fund_api, 'get_fund_data', sample)
    detail = client.get('/api/fund/000001?source=auto').json
    assert detail['_snapshot']['provider'] == 'legacy'
    assert 'basic_info.fund_name missing' in detail['_data_source']['quality_issues']


def test_backtest_uses_pinned_data(sessions, monkeypatch):
    monkeypatch.setattr(detail_sources.fund_api, 'get_fund_data', sample)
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

    monkeypatch.setattr(detail_sources.fund_api, 'get_fund_data', sample)
    detail = client.get('/api/fund/000001?source=legacy').json
    with sessions() as db:
        db.query(FundDetailSnapshot).one().created_at = datetime(2000, 1, 1)
        db.commit()
    with pytest.raises(ServiceError) as error:
        FundForge(sessions).snapshot("000001", detail["_snapshot"]["id"])
    assert error.value.status == 409


def test_research_does_not_enqueue_local_industry_snapshots(client):
    assert client.post('/api/research/rebuild-industry-performance').status_code in (404, 405)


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
    monkeypatch.setattr(detail_sources, "bridge_detail", upstream)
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
        lambda size: ([{"name": "测试板块", "changePercent": 2.5, "mainNetInflow": 150000000}], "ths"),
    )
    monkeypatch.setattr(overview, "get_market_data_service", lambda: provider)
    result = client.get("/api/market/sectors").json
    assert result["data_date"] == "2026-12-25"
    assert result["data"][0]["raw_main_inflow"] == 1.5


def test_research_etf_outage_retries_online_without_snapshot(client, monkeypatch):
    source = Mock(side_effect=[
        RuntimeError('offline'),
        [{'fund_code': '510300', 'latest_price': 4.2, 'amount': 1000}],
    ])
    monkeypatch.setattr(FundForge.data, 'etf_quotes', source)
    path = '/api/research/etf-tracking'
    assert client.get(path).json['items'] == []
    assert client.get(path).json['items'][0]['fund_code'] == '510300'
    assert source.call_count == 2


def test_pinned_nav_shared_by_sdk_and_http(client, sessions, monkeypatch):
    monkeypatch.setattr(detail_sources.fund_api, "get_fund_data", sample)
    sdk = FundForge(sessions)
    snapshot = sdk.get_detail("000001")["_snapshot"]["id"]
    monkeypatch.setattr(nav, "bridge_nav", lambda *_: pytest.fail("unexpected network"))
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


def test_research_group_summary_uses_full_valid_sample(client, monkeypatch):
    def rankings(category, period, page_size, fresh):
        assert fresh and period == '1y' and page_size == 100
        if category != 'gp':
            return {'data': [], 'source': None}
        return {'source': 'ths', 'data': [
            dict(code=f'{i:06}', name='测试', rank=i, return1m=value, return1y=10-i)
            for i, value in enumerate([None, 0, -3, 18], 1)
        ]}

    monkeypatch.setattr(FundForge.data, 'rankings', rankings)
    board = client.get('/api/research/fund-dashboard?limit=1').json
    assert len(board['missing']) == 5
    card, = board['cards']
    stats = card['summary']
    assert len(card['items']) == 1 and card['items'][0]['fund_code'] == '000001'
    assert stats['total'] == 4 and stats['return_1m_count'] == 3
    assert stats['positive_1m_rate'] == 33.33 and stats['return_1m_median'] == 0
    assert stats['return_3m_count'] == 0 and stats['return_3m_median'] is None


def test_research_overlap_uses_one_provider_and_matches_share_codes(client, monkeypatch):
    def rankings(category, period, page_size, source, fresh):
        assert fresh
        assert category == 'gp' and page_size == 100
        assert source == ('auto' if period == '1m' else 'ths')
        codes = ['000001', '000002'] if period == '1m' else ['000003', '000001', '000004']
        return dict(success=True, source='ths', data=[
            dict(code=code, name='同名基金', rank=i, return1m=0, return1y=None if code == '000004' else 10)
            for i, code in enumerate(codes, 1)
        ])

    monkeypatch.setattr(FundForge.data, 'rankings', rankings)
    url = '/api/research/ranking-overlap'
    result = FundForge.ranking_overlap()
    assert client.get(url).json == result
    assert [(r['code'], r['short_rank'], r['annual_rank']) for r in result['items']] == [
        ('000001', 1, 2), ('000002', 2, None), ('000003', None, 1),
    ]
    assert client.get(url + '?period=1y').status_code == 400
    monkeypatch.setattr(FundForge.data, 'rankings', Mock(side_effect=[
        {'success': True, 'source': 'ths'}, {'success': False},
    ]))
    assert client.get(url).status_code == 503


@pytest.mark.parametrize("path", ["/api/watchlist", "/api/backtest/strategy", "/api/backtest/fixed-investment"])
def test_writes_require_same_origin_and_object(client, path):
    assert client.post(path, headers={"Origin": "https://example.org"}, json={}).status_code == 403
    response = client.post(path, headers={"Origin": "http://localhost"}, json=["invalid"])
    assert response.status_code == 400 and response.json["error"]
    assert client.get("/api/not-a-route").is_json


def test_estimate_duplicate_preserves_outer_writes(sessions, monkeypatch):
    from fundforge.infrastructure.database.models import FundEstimate

    with sessions() as db:
        db.add(FundEstimate(fund_code="000001", name="原名称"))
        db.commit()
        db.add(FundTrend(fund_code="000001", net_worth_trend_json="[]"))
        # Simulate the first lookup missing an estimate that exists by INSERT time.
        query_type = type(db.query(FundEstimate))
        first = query_type.first
        missed = False

        def lookup(query):
            nonlocal missed
            if not missed:
                missed = True
                return None
            return first(query)

        monkeypatch.setattr(query_type, "first", lookup)
        valuation._upsert_fund_estimate(db, "000001", name="新名称")
        db.commit()
        assert db.query(FundTrend).one().fund_code == "000001"
        assert db.query(FundEstimate).one().name == "新名称"


def test_sector_missing_values_and_limit(monkeypatch):
    from fundforge.data.markets import overview
    from fundforge.data.markets.sectors import _format_board

    monkeypatch.setattr(overview.bridge, "sectors", lambda: [{"name": "A"}, {"name": "B"}])
    assert overview.sector_rows(1) == [{"name": "A"}]
    assert _format_board({})["raw_main_inflow"] is None
    assert _format_board({"changePercent": 0})["change_pct"] == "0%"
    assert overview._fmt_pct(None) is None
    assert overview._fmt_pct(0) == "+0.00%"


def test_compare_recalculates_legacy_cache(sessions, monkeypatch):
    from fundforge.infrastructure.database.models import FundRiskMetrics

    points = sample('000001')['net_worth_trend']
    points[15]['cash_dividend'] = .2
    with sessions() as db:
        db.add(FundTrend(fund_code='000001', net_worth_trend_json=json.dumps(points)))
        db.add(FundRiskMetrics(fund_code='000001', sharpe_ratio_1y=999, max_drawdown_all=42))
        db.commit()
    monkeypatch.setattr(FundForge.data, 'fetch_detail', lambda code: None)
    sdk = FundForge(sessions)
    for refresh in (False, True):
        report = sdk.compare(['000001'], refresh=refresh)['000001']
        assert report['data_source'] == ('stale_cache' if refresh else 'cache')
        assert report['risk_metrics']['max_drawdown_all'] == 0
        assert report['risk_metrics']['sharpe_ratio_1y'] is None
        assert report['risk_metrics']['methodology']['basis'] == 'reinvest'
