"""Offline fixtures for genuinely independent fallbacks, units, identity and report dates."""

import json
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
import requests
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from apps.api import dependencies
from apps.api.main import create_app
from fundforge import DataGateway, FundForge
from fundforge.core.errors import ServiceError
from fundforge.data.cache import http
from fundforge.data.cleaning.rankings import FIELDS
from fundforge.data.funds import fund_rankings, fund_research, nav, public_funds
from fundforge.data.providers.eastmoney.fund import public as em_public
from fundforge.data.providers.eastmoney.fund import rankings as em_rank
from fundforge.data.providers.eastmoney.fund import research as em
from fundforge.data.providers.eastmoney.fund.funds import fund_api
from fundforge.data.providers.jisilu import public as jisilu
from fundforge.data.providers.sina import public as sina_public
from fundforge.data.providers.ths import funds as ths
from fundforge.data.providers.ths import rankings as ths_rank
from fundforge.infrastructure.database.models import Base

CODE = "110022"


@pytest.fixture
def fixture(monkeypatch):
    monkeypatch.delenv("FUND_DEFAULT_SOURCE", raising=False)
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine)
    monkeypatch.setattr(dependencies, "SessionLocal", sessions)
    for module in (ths, http, em, em_public, jisilu, sina_public, ths_rank, em_rank):
        monkeypatch.setattr(module, "get", Mock(side_effect=ConnectionError("offline")))
    monkeypatch.setattr(fund_api, "get_fund_data", Mock(side_effect=ConnectionError("offline")))
    yield FundForge(sessions), create_app(initialize_database=False).test_client()
    engine.dispose()


def test_ths_without_eastmoney(fixture, monkeypatch):
    sdk, client = fixture
    fields = {
        "基金代码": CODE,
        "基金简称": "示例",
        "投资类型": "股票型",
        "基金经理": "甲、乙",
        "管理费": "1.20%",
    }
    html = (
        'var fundCode="110022";<ul class="g-dialog">'
        + ''.join(f'<li><b class="key">{k}</b><span class="value">{v}</span></li>' for k, v in fields.items())
        + '</ul>'
    )

    def fetch(url, **kwargs):
        if "interduce" in url:
            return html
        if "quarter_year" in url:
            return json.dumps(
                {
                    "nowFqNetRate": {"year": "12.1"},
                    "nowCommonTypeRank": {"year": [1, 12]},
                    "quarterFqNetRate": {"2024-03-31": 0},
                    "quarterCommonTypeRankInfo": {"2024-03-31": [2, 9]},
                }
            )
        if "portfolioindex" in url:
            return (
                html
                + 'var stockList={"2024":{"1":[{"date":"2024-03-31","stockcode":"000001","ratio":"0"}]}};'
            )
        return 'var ljjz_110022=[["20240101",2]]; var dwjz_110022=[["20240101",1.25]];'

    monkeypatch.setattr(ths, "get", fetch)
    result = sdk.get_detail(CODE)
    assert result["_data_source"]["fallback"] and result["_data_source"]["used"] == "ths"
    assert result["fees_pct"]["management"] == 1.2
    assert result["portfolio"]["stock_codes"][0]["ratio"] == 0
    assert result["accumulated_net_worth"][0]["position_percentage"] == 2
    assert result["peer_performance"]["trailing"]["1_year_return"]["total"] == 12
    assert result["peer_performance"]["quarter"]["2024-03-31"]["rank"] == 2
    assert sdk.nav_history(CODE, snapshot_id=result["_snapshot"]["id"])["data"][0]["net_worth"] == 1.25
    response = client.get(f"/api/fund/{CODE}?source=ths")
    assert response.status_code == 200 and response.json["portfolio"]["report_date"] == "2024-03-31"
    fund_api.get_fund_data.assert_called_once()
    with pytest.raises(ValueError):
        ths.profile("999999")


def test_eastmoney_without_ths(fixture, monkeypatch):
    sdk, _ = fixture
    monkeypatch.setattr(
        fund_api,
        "get_fund_data",
        lambda code: dict(
            basic_info=dict(fund_code=code, fund_name="示例"),
            net_worth_trend=[dict(date="2024-01-01", net_worth=1.2)],
            realtime_estimate=dict(net_worth_date="2024-01-02", net_worth=1.3),
        ),
    )

    def archive(url, **kwargs):
        if "fhsp" in url:
            return """<title>110022</title><table class="comm"><tr><td>2024</td><td>1</td><td>2</td>
            <td>每10份派现金0.3元</td><td>3</td></tr></table>"""
        return """<title>110022</title><table class="info"><th>基金代码</th><td>110022</td><th>基金简称</th>
        <td>示例</td><th>托管费率</th><td>0.20%（年）</td></table>
        <table class="ui-table-hover"><tr><th>区间</th><th>近1年</th></tr>
        <tr><td>阶段涨幅</td><td>5%</td></tr><tr><td>同类排名</td><td>2|16</td></tr></table>"""

    monkeypatch.setattr(em, "get", archive)
    monkeypatch.setattr(
        em_public,
        "get",
        lambda *a, **kw: json.dumps(
            {
                "Expansion": "2024-03-31",
                "Datas": {
                    "fundStocks": [{"GPDM": "00700", "JZBL": "1.2%"}],
                    "fundboods": [{"ZQDM": "123456", "ZJZBL": "0"}],
                },
            }
        ),
    )
    result = sdk.get_detail(CODE)
    assert result["realtime_estimate"]["net_worth"] == 1.3
    assert result["dividends"][0]["cash_per_10"] == 0.3
    assert result["fees_pct"]["custody"] == 0.2
    assert result["portfolio"]["top10_stock_pct"] == 1.2
    assert result["portfolio"]["bond_codes"][0]["ratio"] == 0
    assert result["peer_performance"]["trailing"]["1_year_return"]["rank"] == 2


def test_report_period_is_exact(fixture, monkeypatch):
    sdk, client = fixture
    html = """<div class="boxitem"><h4><a href="/110022.html">示例</a><font class="px12">2023-12-31</font></h4>
    <table><thead><tr><th>序号</th><th>代码</th><th>名称</th><th>占净值比例</th><th>持仓市值（万元）</th></tr></thead>
    <tbody><tr><td>1</td><td>600000</td><td>银行</td><td>--</td><td>1,234.56</td></tr></tbody></table></div>"""
    monkeypatch.setattr(em, "get", lambda url, **kw: html if "jjcc" in url else "")
    report = sdk.holdings(CODE, "20231231")
    assert report["source"] == "eastmoney" and report["failed_sources"] == ["ths"]
    assert report["stock_codes"][0]["market_value_10k_cny"] == 1234.56 and report["top10_stock_pct"] is None
    assert client.get("/api/fund/110022/holdings?report_date=20240331").status_code == 404
    assert client.get("/api/fund/110022/holdings?report_date=20240231").status_code == 400


def test_money_market_is_not_nav(fixture, monkeypatch):
    sdk, _ = fixture
    monkeypatch.setattr(
        ths, "profile", lambda code: dict(basic_info=dict(fund_code=code, fund_name="示例货币", is_hb=True))
    )
    monkeypatch.setattr(
        ths, "nav_rows", lambda code, kind="dwjz": [dict(date="20240102", nav=0.5 if kind == "dwjz" else 1.6)]
    )
    result = sdk.get_detail(CODE)
    assert result["money_market"]["annualized_7d_pct"][0]["value"] == 1.6
    assert not result["net_worth_trend"] and not result["realtime_estimate"]
    assert not sdk.nav_history(CODE, snapshot_id=result["_snapshot"]["id"])["success"]
    assert not nav.ths_nav(CODE)
    response = Mock()
    response.json.return_value = dict(
        TotalCount=1, Data=dict(FundType="005", LSJZList=[dict(FSRQ="20240101", DWJZ="0.25")])
    )
    monkeypatch.setattr(requests, "get", lambda *a, **kw: response)
    assert not nav.eastmoney_nav(CODE, "", "")


def test_rankings_are_pinned_and_paginated(fixture, monkeypatch):
    sdk, client = fixture
    payload = {
        "data": {"data": {"1": {"code": CODE, "name": "示例", "F011": "2.4%"}}, "info": {"count": 501}}
    }
    monkeypatch.setattr(ths_rank, "get", lambda url, **kw: "g(" + json.dumps(payload) + ")")
    page = client.get("/api/fund/rankings?period=1y&category=gp&page=2&page_size=20").json
    assert page["source"] == "ths" and page["total_count"] == 501
    assert page["data"][0]["return1y"] == 2.4 and page["data"][0]["rank"] == 21
    assert not sdk.rankings(source="eastmoney")["success"]
    assert client.get("/api/fund/rankings?page_size=501").status_code == 400


def test_independent_sources(fixture, monkeypatch):
    sdk, _ = fixture
    monkeypatch.setattr(
        jisilu,
        "get",
        lambda *a, **kw: json.dumps({"rows": [{"cell": {"fund_id": "513000", "discount_rt": "-2%"}}]}),
    )
    assert sdk.qdii()["data"][0]["premium_pct"] == -2
    with pytest.raises(ServiceError):
        sdk.qdii("X")
    frame = Mock()
    frame.to_dict.return_value = [
        {"报告期": "2024-03-31", "股票代码": "000001", "基金覆盖家数": 3, "股票简称": "银行"},
        {"报告期": "2023-12-31", "基金覆盖家数": 5},
    ]
    monkeypatch.setitem(sys.modules, "akshare", SimpleNamespace(fund_report_stock_cninfo=lambda date: frame))
    assert sdk.institutional_holdings("20240331")["data"][0]["fund_count"] == 3


def test_host_cooldown(monkeypatch):
    monkeypatch.setattr(http, "_failures", {})
    request = Mock(side_effect=requests.Timeout())
    monkeypatch.setattr(requests, "get", request)
    for _ in range(3):
        with pytest.raises(requests.Timeout):
            http.get("https://one.invalid/path")
    with pytest.raises(ConnectionError):
        http.get("https://one.invalid/another")
    with pytest.raises(requests.Timeout):
        http.get("https://two.invalid/path")
    assert request.call_count == 4


def test_offline_snapshot_keeps_disclosure_and_expiry(fixture, monkeypatch):
    sdk, _ = fixture
    profile = Mock(
        side_effect=[
            dict(basic_info=dict(fund_code=CODE, fund_name="示例"), fees_pct={"management": 0.5}),
            None,
        ]
    )
    monkeypatch.setattr(ths, "profile", profile)
    live = sdk.get_detail(CODE)
    cached = sdk.get_detail(CODE)
    assert cached["_data_source"]["used"] == "cache"
    assert live["_snapshot"] == cached["_snapshot"] and cached["fees_pct"]["management"] == 0.5


def test_etf_ranking_reuses_provider(fixture, monkeypatch):
    from fundforge.data.funds import etf

    monkeypatch.setattr(etf, "_performance", etf.QueryCache())
    monkeypatch.setattr(etf.time, "sleep", lambda n: None)
    row = dict.fromkeys(FIELDS, 0.0)
    row.update(code="510300", name="示例ETF", daily_return=0.1, nav=1.5)
    fetch = Mock(return_value=dict(success=True, data=[row], total_count=51, source="ths"))
    monkeypatch.setattr(fund_rankings, "rankings", fetch)
    assert DataGateway.etf_performance()["510300"]["return_1y"] == 0
    assert fetch.call_args.kwargs["source"] == "ths"


def test_disclosure_archive_is_period_and_source_specific(fixture, monkeypatch):
    from fundforge.infrastructure.database.models import FundDisclosure

    sdk, client = fixture
    stamp = "2025-12-31"
    fof = public_funds.portfolio([], [], [{"code": "000002", "ratio": 8.1}], stamp, "ths")
    monkeypatch.setattr(ths, "holdings", Mock(side_effect=[fof, fof, {}, {}, {}]))
    assert sdk.holdings(CODE, stamp)["cached"] is False
    assert not sdk.holdings(CODE, stamp)["cached"]
    with sdk.sessions() as db:
        assert db.query(FundDisclosure).count() == 1
    cached = client.get(f"/api/fund/{CODE}/holdings?report_date=20251231").json
    assert cached["cached"] and cached["report_date"] == stamp and cached["source"] == "ths"
    assert cached["fund_codes"] == fof["fund_codes"]
    assert not sdk.holdings(CODE, stamp, "eastmoney")["success"]
    assert not sdk.holdings(CODE, "2025-09-30")["success"]
    assert not sdk.holdings(CODE)["success"]


def test_partial_refresh_preserves_profile_and_zero_returns(fixture):
    from datetime import datetime, timedelta

    from fundforge.data.cache.fund_cache import save_sections
    from fundforge.infrastructure.database.models import FundBasicInfo, FundTrend

    sdk, _ = fixture
    with sdk.sessions() as db:
        save_sections(
            db,
            CODE,
            dict(
                basic_info=dict(fund_name="示例", company="甲", fund_type="股票型", current_rate=0),
                performance={"1_year_return": 4.5},
                net_worth_trend=[{"date": "2024-03-01", "net_worth": 1.4}],
            ),
        )
        db.commit()
        rec = db.query(FundBasicInfo).one()
        rec.updated_time = datetime.now() - timedelta(days=8)
        db.commit()
        save_sections(db, CODE, {"performance": {"1_year_return": 0}})
        db.commit()
        save_sections(
            db,
            CODE,
            dict(basic_info=dict(company="--", current_rate=None), performance={}, net_worth_trend=[]),
        )
        db.commit()
        assert rec.return_1y == 0 and rec.current_rate == 0 and rec.fund_type == "股票型"
        assert json.loads(rec.basic_json)["company"] == "甲"
        assert json.loads(db.query(FundTrend).one().net_worth_trend_json)[0]["net_worth"] == 1.4


def test_nav_join_uses_dates_and_does_not_extend_history(fixture, monkeypatch):
    sdk, _ = fixture
    monkeypatch.setattr(nav, "bridge_nav", lambda *args: [])
    monkeypatch.setattr(ths, "profile", lambda code: dict(basic_info=dict(is_hb=False)))
    monkeypatch.setattr(
        ths,
        "nav_rows",
        lambda code, kind="dwjz": (
            [{"date": "20240102", "nav": 1.2}, {"date": "20240101", "nav": 1.1}]
            if kind == "dwjz"
            else [{"date": "20240101", "nav": 1.6}, {"date": "20240103", "nav": 1.9}]
        ),
    )
    data = sdk.nav_history(CODE)["data"]
    assert [r["net_worth"] for r in data] == [1.1, 1.2]
    assert data[0]["cumulative_nav"] == 1.6 and "cumulative_nav" not in data[1]


def test_inconsistent_ranking_is_rejected(fixture, monkeypatch):
    sdk, client = fixture
    row = dict(code=CODE, name="示例")
    monkeypatch.setattr(fund_rankings, "eastmoney_page", lambda *args, **kwargs: ([row, row], 100))
    assert not sdk.rankings(source="eastmoney")["success"]
    assert client.get("/api/fund/rankings?page=NaN").status_code == 400
    assert client.get("/api/fund/institutional-holdings?report_date=20240331&limit=n").status_code == 400


def test_regulatory_share_class_and_document_integrity(fixture, monkeypatch):
    sdk, client = fixture

    def section(code, unit):
        return f"""<table><tr><td>净值日报示例({code})</td><td>
        <a href="../disclose/list_net_classification.do">更多</a></td></tr></table>
        <table><tr><td>估值日期</td><td>单位净值</td><td>累计净值</td></tr>
        <tr><td>2024-01-02</td><td>{unit}</td><td>2.4</td></tr></table>"""

    page = (
        """<table><tr><td>基金名称</td><td>示例</td><td>基金代码</td>
        <td id="sp_fundCode">110021</td></tr></table>
        <table><tr><td><a href="../disclose/instance_show_pdf_id.do?instanceid=456">示例：第一季度报告</a></td>
        <td>2024-04-15</td></tr>
        <tr><td><a href="https://other.invalid/instance_show_pdf_id.do?instanceid=21">错误文件</a></td>
        <td>2024-04-15</td></tr></table>"""
        + section("110021", 3.9)
        + section(CODE, 1.23)
    )

    def fetch(url, **kwargs):
        if 'validate_fund.do' in url:
            return '{"isSuccess":true,"fundId":21}'
        if 'fund_detail_search.do' in url:
            return page
        raise ConnectionError

    monkeypatch.setattr(http, "get", fetch)
    report = client.get("/api/fund/110022/filings").json["data"]
    assert report["primary_code"] == "110021" and report["recent"][0]["net_worth"] == 1.23
    assert len(report["documents"]) == 1 and report["documents"][0]["kind"] == "季度报告"
    assert report["documents"][0]["url"].startswith("https://eid.csrc.gov.cn/")
    assert not sdk.filings("110023")["success"]
    fresh = sdk.get_detail(CODE)
    assert not fresh["net_worth_trend"] and fresh["realtime_estimate"]["net_worth"] == 1.23
    assert fresh["_data_source"]["used"] == "csrc"
    monkeypatch.setattr(
        fund_api,
        "get_fund_data",
        lambda code: dict(
            basic_info=dict(fund_code=code, fund_name="示例"),
            net_worth_trend=[dict(date="2024-01-02", net_worth=1.24)],
        ),
    )
    result = sdk.get_detail(CODE)
    assert result["regulatory"]["recent"][0]["difference"] == 0.01
    assert result["net_worth_trend"][0]["net_worth"] == 1.24


def test_explicit_ths_never_replays_an_integrated_report(fixture, monkeypatch):
    sdk, client = fixture
    monkeypatch.setattr(
        fund_api, "get_fund_data", lambda code: dict(basic_info=dict(fund_code=code, fund_name="示例"))
    )
    assert sdk.get_detail(CODE)["_data_source"]["mode"] == "integrated"
    assert client.get("/api/fund/110022?source=ths").status_code == 404


def test_partial_history_does_not_erase_fof_archive(fixture, monkeypatch):
    sdk, _ = fixture
    stamp = "2024-12-31"
    bond = {"code": "123456", "ratio": 3}
    fund = {"code": "000003", "ratio": 6}
    monkeypatch.setattr(
        public_funds,
        "eastmoney_holdings",
        lambda code: public_funds.portfolio([], [bond], [fund], stamp, "eastmoney"),
    )
    monkeypatch.setattr(
        em,
        "historical_holdings",
        Mock(side_effect=[public_funds.portfolio([], [bond], [], stamp, "eastmoney"), {}]),
    )
    assert sdk.holdings(CODE, source="eastmoney")["fund_codes"] == [fund]
    assert sdk.holdings(CODE, stamp, "eastmoney")["bond_codes"] == [bond]
    cached = sdk.holdings(CODE, stamp, "eastmoney")
    assert cached["cached"] and cached["fund_codes"] == [fund]


def test_detail_industry_requires_matching_report_and_stock(fixture, monkeypatch):
    stamp = "2025-03-31"
    stock = dict(code="000001", ratio=3, change_pct_points=-0.23, market_value_10k_cny=120)
    report = public_funds.portfolio([stock, dict(stock, code="000002")], [], [], stamp, "ths")
    monkeypatch.setattr(ths, "holdings", lambda *_: report)
    extra = public_funds.portfolio([dict(stock, industry="银行", ratio=9)], [], [], stamp, "eastmoney")
    fetch = Mock(return_value=extra)
    monkeypatch.setattr(public_funds, "eastmoney_holdings", fetch)
    assert fund_research._detail_holdings(CODE, True)["stock_codes"] == report["stock_codes"]
    fetch.assert_not_called()
    result = fund_research._detail_holdings(CODE, False)
    for key in ("stock_codes", "stock_codes_new"):
        assert result[key][0] == dict(stock, industry="银行")
        assert not result[key][1].get("industry")
    extra["report_date"] = "2024-12-31"
    assert fund_research._detail_holdings(CODE, False)["stock_codes"] == report["stock_codes"]
    fetch.side_effect = ConnectionError()
    assert fund_research._detail_holdings(CODE, False)["stock_codes"] == report["stock_codes"]


def test_archive_charts_extend_recent_data(monkeypatch):
    def table(headers, rows):
        head = "".join(f"<th>{cell}</th>" for cell in headers.split())
        body = "".join(
            "<tr>" + "".join(f"<td>{cell}</td>" for cell in row.split()) + "</tr>"
            for row in rows
        )
        return f"<title>{CODE}</title><table class='comm'><tr>{head}</tr>{body}</table>"

    def archive(url, **kwargs):
        if "gmbd" in url:
            assert "mode=0" in url and CODE in kwargs["referer"]
            return table(
                "日期 期间申购（亿份） 期间赎回（亿份） 期末总份额（亿份） 期末净资产（亿元） 净资产变动率",
                ["2024-03-31 1 0 12 19 4%", "invalid 1 2 3 4 5", "2014-09-30 0 --- 9 10 -2.5%",
                 "2014-06-27 --- --- --- 11 ---"],
            )
        if "cyrjg" in url:
            return table(
                "公告日期 机构持有比例 个人持有比例 内部持有比例 总份额（亿份）",
                ["2014-12-31 40% 60% 0.12% 12"],
            )
        return table(
            "报告期 股票占净比 债券占净比 现金占净比 净资产（亿元）",
            ["2014-09-30 90% --- 8% 13"],
        )

    monkeypatch.setattr(em, "get", archive)
    sections = {
        "scale_history": em.scale_history(CODE),
        "holder_structure": em.holder_history(CODE),
        "asset_allocation": em.allocation_history(CODE),
    }
    detail = {"scale_fluctuation": {
        "categories": ["2024-03-31", "2024-06-30"],
        "series": [{"y": 19.01}, {"y": 23}],
    }}
    origins = {}
    fund_research._extend_charts(detail, sections, origins)
    assert detail["scale_fluctuation"]["series"] == [
        {"y": 11, "mom": None}, {"y": 10, "mom": "-2.50%"}, {"y": 19.01}, {"y": 23}
    ]
    flows = detail["subscription_redemption"]
    assert flows["categories"] == ["2014-09-30", "2024-03-31"]
    assert flows["series"][1]["data"] == [None, 0]
    assert detail["asset_allocation"]["series"][-1]["data"] == [13]
    assert detail["holder_structure"]["series"][2]["data"] == [0.12]
    assert set(origins) == set(detail)
    fund_research._extend_charts(detail, {}, origins)
    assert detail["subscription_redemption"] == flows
    monkeypatch.setattr(em, "get", lambda *a, **kw: table("日期 错误单位", ["2014-09-30 20"]))
    with pytest.raises(ValueError):
        em.scale_history(CODE)
