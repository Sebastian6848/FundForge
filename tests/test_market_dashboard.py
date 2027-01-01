"""Offline market board contracts. Never rely on a live exchange session."""

from datetime import datetime
from types import SimpleNamespace

import pytest

from apps.api.main import create_app
from fundforge import DataGateway
from fundforge.data.cache import dashboard
from fundforge.data.cache.queries import QueryCache
from fundforge.data.markets import overview
from fundforge.data.markets.dashboard import headlines, sessions, world
from fundforge.data.providers.cnn import api as cnn
from fundforge.data.providers.tradingview import board as tv
from fundforge.data.providers.yahoo import board as yahoo
from fundforge.infrastructure.http import rss


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    monkeypatch.setattr(dashboard, "_cache", QueryCache())
    monkeypatch.setattr(dashboard, "_last", QueryCache())


def test_sessions():
    def states(instant):
        return {r["city"]: r["status"] for r in sessions.sessions(datetime.fromisoformat(instant))["data"]}

    assert states("2026-12-25T15:00:00Z")["纽约"] == "已休市"
    assert states("2026-12-24T18:30:00Z")["纽约"] == "盘后"
    assert states("2026-12-24T14:00:00Z")["纽约"] == "盘前"
    assert states("2026-07-07T13:35:00Z")["纽约"] == "盘中"
    assert states("2026-07-07T04:05:00Z")["上海"] == "午休"
    assert states("2026-07-07T04:05:00Z")["香港"] == "午休"
    assert states("2026-07-07T04:05:00Z")["东京"] == "盘中"
    assert states("2026-07-07T07:05:00Z")["伦敦"] == "盘中"
    assert states("2027-02-12T02:00:00Z")["上海"] == "已休市"
    assert states("2027-02-15T02:00:00Z")["上海"] == "盘中"


def test_scanner_and_bridge_supplement(monkeypatch):
    ts = 1798182000
    rows = [
        {"s": "SP:SPX", "d": [123, 2.5, 3, ts, ts - 86400, 111, ts - 300, 120, ts, None]},
        {"s": "SSE:000001", "d": [10, 0, 0, ts]},
        {"s": "TVC:DJI", "d": [0, 0, 0, ts]},
    ]
    monkeypatch.setattr(tv, "_scan", lambda *a, **kw: rows)
    monkeypatch.setattr(
        overview.bridge,
        "indices",
        lambda: {"data": [{"name": "上证指数", "price": "10"}, {"name": "道琼斯", "price": "-"}]},
    )
    result = DataGateway().market_index()
    assert [r["name"] for r in result["data"]] == ["上证指数", "标普500"]
    assert result["data"][1]["change_pct"] == "+2.50%"
    assert tv.snapshots()["SPX"]["points"] == [[ts - 300, 120], [ts, 123]]


def test_yahoo_series_filter_and_fallback(monkeypatch):
    ts = 1798135200
    chart = {
        "meta": {
            "symbol": "^GSPC",
            "regularMarketPrice": 102,
            "previousClose": 100,
            "regularMarketTime": ts,
            "exchangeTimezoneName": "America/New_York",
        },
        "timestamp": [ts - 86400, ts - 900, ts - 600, ts - 300, ts + 300],
        "indicators": {"quote": [{"close": [99, None, 101, float("nan"), 105]}]},
    }
    assert yahoo.parse_chart(chart, "^DJI") is None
    quote = yahoo.parse_chart(chart, "^GSPC")
    assert quote["points"] == [[ts - 600, 101], [ts, 102]]
    assert quote["pct"] == pytest.approx(2)
    assert quote["change"] == 2
    monkeypatch.setattr(tv, "snapshots", lambda: None)
    monkeypatch.setattr(yahoo, "intraday", lambda key: quote if key == "SPX" else None)
    payload = DataGateway().world_market("us")
    assert payload["data"][0]["source"] == "Yahoo Finance"
    assert "DJI" in payload["missing"]
    assert "price" not in payload["data"][1]
    client = create_app(initialize_database=False).test_client()
    assert client.get("/api/market/world?region=us").json == payload
    assert client.get("/api/market/world?region=unknown").status_code == 400
    assert client.get("/api/market/heatmap?market=all").status_code == 400
    snapshot = {"price": 105, "points": [], "as_of": "2026-12-23T16:00:00-05:00"}
    assert world._combine("SPX", "SPX", "us", snapshot, False, quote, False)["points"] == []


def test_cnn_score_and_invalid_range(monkeypatch):
    item = {"score": 0, "rating": "extreme fear", "timestamp": "2026-12-24T14:00:00Z", "previous_close": 12}
    response = SimpleNamespace(raise_for_status=lambda: None, json=lambda: {"fear_and_greed": item})
    monkeypatch.setattr(cnn.requests, "get", lambda *a, **kw: response)
    assert cnn.sentiment()["change"] == -12
    item["score"] = 101
    with pytest.raises(ValueError):
        cnn.sentiment()


def test_heatmap_weights_and_universe(monkeypatch):
    def scan(region, **params):
        assert "industry.tr" in params["columns"]
        if region == "china":
            return [{"s": "SSE:600001", "d": ["600001", "Finance", 100, 2, 1, "CNY", "stock", "样例银行"]}]
        if "symbols" in params:
            assert params["symbols"]["groups"][0]["values"] == ["SP:SPX"]
        return [
            {"s": "NYSE:X", "d": ["X", "Finance", 10, 11, 10, "USD", "stock", "X Inc.", "银行"]},
            {"s": "NASDAQ:Y", "d": ["Y", "Finance", 20, 9, -10, "USD", "stock", "Y Inc.", "保险"]},
            {"s": "NASDAQ:Z", "d": ["Z", "Finance", 20, 9, None, "USD", "stock"]},
            {"s": "OTC:A", "d": ["A", "Finance", 10, 1, 0, "USD", "stock"]},
        ]

    monkeypatch.setattr(tv, "_scan", scan)
    gateway = DataGateway()
    row = gateway.market_heatmap("adr")["data"][0]
    assert [g["name"] for g in row["industries"]] == ["银行", "保险"]
    assert row["cap"] == 290 and row["count"] == 2 and row["gainers"] == 1
    assert row["pct"] == pytest.approx(-10 / 3)
    assert row["leaders"][0]["code"] == "Y"
    assert [s["name"] for s in row["movers"]] == ["Y Inc.", "X Inc."]
    assert gateway.market_heatmap("cn")["data"][0]["movers"][0]["name"] == "样例银行"
    assert gateway.market_heatmap("cn")["data"][0]["cap"] == 200
    sp = gateway.market_heatmap("sp500")["data"][0]
    assert sp["cap"] == 300
    assert len(sp["industries"]) == 3


def test_rss_and_headlines(monkeypatch):
    content = b"""<rss><channel>
      <item><title>Stocks</title><pubDate>Thu, 24 Dec 2026 15:00:00 -0500</pubDate><link>https://example.org/story</link></item>
      <item><title>Bad</title><pubDate>Thu, 24 Dec 2026 15:00:00 -0500</pubDate><link>javascript:void(0)</link></item>
    </channel></rss>"""
    monkeypatch.setattr(
        rss.requests, "get", lambda *a, **kw: SimpleNamespace(content=content, raise_for_status=lambda: None)
    )
    monkeypatch.setattr(headlines.bbc, "business_news", list)
    payload = DataGateway().world_news()
    assert payload["missing"] == ["BBC"]
    assert len(payload["data"]) == 1
    assert payload["data"][0]["published"] == "2026-12-24T20:00:00+00:00"


def test_cache_expiry_and_isolation():
    result, stale = dashboard.read("quote", lambda: {"price": 1}, ttl=-1)
    assert not stale
    result["price"] = 2
    assert dashboard.read("quote", lambda: None) == ({"price": 1}, True)
    assert dashboard.read("other", lambda: None) == (None, True)


def test_local_quote_fallback(monkeypatch):
    monkeypatch.setattr(tv, "snapshots", dict)
    monkeypatch.setattr(yahoo, "intraday", lambda key: None)
    monkeypatch.setattr(
        world.sina,
        "get_market_index",
        lambda: {
            "data": [{"name": "上证指数", "price": "102.50", "prev_close": 100}],
            "source": "stale_cache",
        },
    )
    result = DataGateway().world_market("asia")
    row = result["data"][0]
    assert row["stale"] and row["pct"] == pytest.approx(2.5)
    assert row["source"] == "新浪财经" and row["points"] == []


def test_turnover_uses_seven_trading_days(monkeypatch):
    from fundforge.data.providers.baidu.volume import VolumeClient

    client = VolumeClient()
    days = [
        "2026-12-14",
        "2026-12-15",
        "2026-12-16",
        "2026-12-17",
        "2026-12-18",
        "2026-12-21",
        "2026-12-22",
        "2026-12-23",
    ]
    content = [{"marketDate": day, "data": {"amount": "12.34"}} for day in days]
    response = {"ResultCode": 0, "Result": {"trend": [{"content": content}] * 4}}
    monkeypatch.setattr(client.baidu_session, "get", lambda *a, **kw: SimpleNamespace(json=lambda: response))
    rows = client.get_a_volume_7days()["data"]
    assert [row["date"] for row in rows] == days[:0:-1]
    assert rows[0]["total"] == "12.34亿"


def test_daily_history_alignment():
    chart = {
        "meta": {"symbol": "^HSI", "exchangeTimezoneName": "Asia/Hong_Kong", "regularMarketTime": 180000},
        "timestamp": [0, 60000, 61000, 62000, 150000, 190000],
        "indicators": {"quote": [{"volume": [None, 2, 3, 0, 4, 5], "close": [1, None, -1, None, "nan", 3]}]},
    }
    assert yahoo.parse_daily(chart, "^HSI", "volume") == [["1970-01-02", 3], ["1970-01-03", 4]]
    assert yahoo.parse_daily(chart, "^HSI", "close") == [["1970-01-01", 1]]
    assert yahoo.parse_daily(chart, "other", "volume") == []


def test_trends_by_group(monkeypatch):
    from fundforge.data.providers.baidu.api import volume

    monkeypatch.setattr(
        volume,
        "turnover",
        lambda: [{"date": "2026-12-25", "total": 10, "shanghai": 5, "shenzhen": 4, "beijing": 1}],
    )

    def daily(key, field):
        if key == "GAS":
            raise TimeoutError
        return [["2026-12-24", 100 if field == "volume" else 55]]

    monkeypatch.setattr(yahoo, "daily", daily)
    gateway = DataGateway()
    cn = gateway.market_trends("cn")
    assert [r["points"][0][1] for r in cn["data"]] == [10, 5, 4, 1]
    assert cn["data"][0]["unit"] == "亿元"
    assert gateway.market_trends("indices")["data"][0]["points"][0][1] == 100
    result = gateway.market_trends("energy")
    assert result["success"] and result["missing"] == ["天然气"]
    assert result["data"][0]["points"][0][1] == 55
    client = create_app(initialize_database=False).test_client()
    assert client.get("/api/market/trends?group=energy").json == result
    assert client.get("/api/market/trends?group=bad").status_code == 400


def test_mainland_industry_drilldown(monkeypatch):
    def scan(region, **query):
        assert region == "china" and query["columns"][-1] == "industry.tr"
        return [
            {"s": "SSE:" + code, "d": [code, "Finance", 10, price, pct, "CNY", "stock", name, group]}
            for code, price, pct, name, group in [
                ("600001", 9, -10, "甲行", "银行"),
                ("600002", 11, 10, "乙行", "银行"),
                ("600003", 12, 20, "丙险", "保险"),
                ("600004", 10, 0, "丁", None),
            ]
        ]

    monkeypatch.setattr(tv, "_scan", scan)
    sector = DataGateway().market_heatmap("cn")["data"][0]
    groups = {g["name"]: g for g in sector["industries"]}
    assert set(groups) == {"银行", "保险", "未分类"}
    assert sum(g["count"] for g in groups.values()) == sector["count"] == 4
    assert sum(g["cap"] for g in groups.values()) == sector["cap"]
    assert groups["银行"]["pct"] == pytest.approx(0)
    assert groups["银行"]["stocks"] == [
        {"code": "600002", "name": "乙行", "pct": 10, "price": 11, "cap": 110},
        {"code": "600001", "name": "甲行", "pct": -10, "price": 9, "cap": 90},
    ]


def test_spot_previous_close_and_timestamp():
    from fundforge.data.providers.jijinhao.metals import parse_spot

    ts = 1798235860000
    spot = parse_spot(
        {
            "JO_92233": {"time": ts, "q63": 3634.34, "q2": 3634.34},
            "JO_92232": {"time": ts, "q63": 42.744, "q2": 42.099},
            "JO_71": {"time": ts, "q63": None},
        }
    )
    assert len(spot) == 2
    assert spot[0]["change_pct"] == "0.00%"
    assert spot[0]["update_time"] == "2026-12-26 05:57:40"
    assert spot[1]["change_pct"] == "1.53%"
    assert spot[1]["price"] == 42.744
    assert parse_spot({"JO_71": {"time": ts, "q63": 785}})[0]["change_pct"] is None


def test_retail_gold_uses_current_quote_and_previous_price():
    from fundforge.data.providers.jijinhao.metals import parse_spot

    rows = parse_spot(
        {
            "JO_52683": {"time": 1798235860000, "q63": 789, "q2": 781, "q70": 8},
            "JO_42660": {"time": 1798235860000, "q63": 1095, "q2": 1095, "showName": "黄金价格"},
        }
    )
    assert [(row["name"], row["price"], row["change_pct"]) for row in rows] == [
        ("中国黄金", 789, "1.02%"),
        ("周大福", 1095, "0.00%"),
    ]
    assert all(row["retail"] for row in rows)


def test_stock_overview_pages_and_venues(monkeypatch):
    import json

    from fundforge.data.providers.sina import beijing
    from fundforge.data.providers.tencent import client as tencent

    quotes = [
        {"s": f"SZSE:{i:06}", "d": [f"{i:06}", "Finance", i, 10, i - 2, "CNY", "stock"]}
        for i in range(1, 24)
    ]
    quotes.append({"s": "SSE:600001", "d": ["600001", "Finance", 500, 10, 3, "CNY", "stock"]})
    monkeypatch.setattr(tv, "_scan", lambda *a, **kw: quotes)

    def batch(codes):
        return [
            {"code": code, "price": price, "marketCap": shares * price / 1e8, "changePercent": pct}
            for code, _, shares, price, pct, *_ in (item["d"] for item in quotes)
            if code in codes
        ]

    monkeypatch.setattr(tencent, "get_realtime_quotes", batch)
    bj = {"symbol": "bj920001", "code": "920001", "trade": 3, "mktcap": 12, "changepercent": 6}
    pages = iter([[bj, bj], [dict(bj, symbol="bj920002", code="920002", trade=0), {"symbol": "sh600001"}]])
    monkeypatch.setattr(beijing, "get", lambda *a, **kw: json.dumps(next(pages)))
    client = create_app(initialize_database=False).test_client()
    url = "/api/stock/overview"
    result = client.get(url).json
    assert result["counts"] == {"sh": 1, "sz": 23, "bj": 1}
    assert result["total"] == 25 and len(result["data"]) == 20
    assert result["breadth"] == [0, 0, 1, 1, 1, 4, 18]
    assert result["data"][0]["cap"] == 120000
    second = client.get(url + "?exchange=sz&page=2").json
    assert [r["code"] for r in second["data"]] == ["000003", "000002", "000001"]
    assert DataGateway().stock_overview("sz", "gain", page_size=100)["total"] == 21
    assert client.get(url + "?exchange=bj&mode=gain").json["data"][0]["code"] == "920001"
    for query in ("page=0", "page_size=x", "page_size=30", "exchange=hk", "mode=price"):
        assert client.get(url + "?" + query).status_code == 400


def test_stock_overview_partial_feed(monkeypatch):
    from fundforge.data.markets.dashboard import stocks

    monkeypatch.setattr(tv, "_scan", lambda *a, **kw: [])
    monkeypatch.setattr(stocks, "beijing_quotes", lambda: [{"code": "920001", "cap": 10, "pct": 0}])
    result = DataGateway().stock_overview("bj", "gain")
    assert result["success"] and result["missing"] == ["sh", "sz"] and result["total"] == 0


def test_mainland_rank_uses_company_market_cap(monkeypatch):
    from fundforge.data.markets.dashboard import stocks
    from fundforge.data.providers.tencent import client as tencent

    # The class-count product would place 688825 below both banks.
    data = [
        ("601939", 21183100000, 11.79, 30842.68),
        ("688825", 4503039000, 35.94, 24397.55),
        ("601288", 319244000000, 7.85, 27473.67),
        ("600519", 1250080000, 1561.12, 19515.27),
        ("600001", 100000000000, 99, None),
    ]
    monkeypatch.setattr(tv, "_scan", lambda *a, **kw: [
        {"s": "SSE:" + code, "d": [code, "Finance", shares, price, 1, "CNY", "stock"]}
        for code, shares, price, _ in data
    ])
    monkeypatch.setattr(tencent, "get_realtime_quotes", lambda codes: [
        {"code": code, "price": price, "marketCap": cap, "changePercent": -1.99}
        for code, _, price, cap in data
    ])
    monkeypatch.setattr(stocks, "beijing_quotes", list)
    for exchange in ("all", "sh"):
        result = DataGateway().stock_overview(exchange)
        assert result["excluded"] == 1
        rows = result["data"]
        assert [row["code"] for row in rows] == ["601939", "601288", "688825", "600519"]
        assert rows[2]["cap"] == pytest.approx(2439755000000)
