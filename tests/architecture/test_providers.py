"""Offline checks for source boundaries and fallback isolation."""

import ast
import re
from importlib import import_module
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "src/fundforge"
SOURCES = PACKAGE / "data/providers"


def test_source_capabilities():
    assert sorted(p.name for p in SOURCES.glob("*.py")) == ["__init__.py"]
    for package in SOURCES.glob("*/__init__.py"):
        name = package.parent.name
        if name != "akshare":  # shared SDK runtime and row helpers
            import_module(f"fundforge.data.providers.{name}.api")


def test_no_provider_internals_in_business_code():
    prefix = "fundforge.data.providers."
    for path in PACKAGE.rglob("*.py"):
        source = path.relative_to(SOURCES).parts[0] if SOURCES in path.parents else None
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            elif isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            else:
                continue
            for name in names:
                if name.startswith(prefix):
                    vendor, _, entry = name[len(prefix) :].partition(".")
                    if source:
                        assert vendor in {source, "akshare"}, (path, name)
                    else:
                        assert entry == "api", (path, name)
                if source:
                    assert not name.startswith("fundforge.infrastructure.database"), (path, name)


def test_financial_endpoints_stay_in_providers():
    for root, suffix in [(PACKAGE, "*.py"), (ROOT / "services/data-bridge/src", "*.ts")]:
        for path in root.rglob(suffix):
            if "providers" not in path.parts:
                assert not re.search(r"https?://[\w.-]+\.[a-z]{2,}", path.read_text(encoding="utf-8")), path


def test_eastmoney_breaker_is_local(monkeypatch):
    from fundforge.data.providers.eastmoney.market_data import request
    from fundforge.infrastructure.http.errors import ConnectionError as FeedError

    calls = []

    def fail(url):
        calls.append(url)
        raise FeedError("offline")

    monkeypatch.setattr(request, "_breaker", request.EastMoneyCircuitBreaker())
    monkeypatch.setattr(request.request, "get_json", fail)
    for _ in range(4):
        with pytest.raises(FeedError):
            request.get_json("https://example.invalid")
    assert len(calls) == 3
    with pytest.raises(FeedError, match="offline"):
        request.request.get_json("https://other.invalid")
    assert len(calls) == 4


def test_bridge_services_use_public_entries():
    root = ROOT / "services/data-bridge/src"
    for path in (root / "services").glob("*.ts"):
        imports = re.findall(r"""from ['"]../providers/([^'"]+)['"]""", path.read_text(encoding="utf-8"))
        for target in imports:
            assert target == "types.js" or re.fullmatch(r"[\w-]+/index\.js", target), (path, target)


def test_industry_fallback_saves_normalized_rows(monkeypatch):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    from fundforge.data.pipelines import industry
    from fundforge.infrastructure.database.models import Base, StockIndustry

    def unavailable():
        raise ConnectionError("offline")

    monkeypatch.setattr(industry.sina, "boards", unavailable)
    monkeypatch.setattr(industry.eastmoney, "boards", lambda: [{"name": "消费", "code": "BK01"}])
    monkeypatch.setattr(industry.eastmoney, "members", lambda board: [("600519", "示例"), ("600519", "重复")])
    monkeypatch.setattr(
        industry.eastmoney,
        "hk_page",
        lambda page, size: ([dict(code="00700", name="港股示例", industry="科技", region="香港")], 1),
    )
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        result = industry.build_stock_industry_dictionary_from_akshare(db)
        assert result["stocks"] == result["hk"]["fetched"] == 1
        rows = {r.stock_code: r for r in db.query(StockIndustry)}
        assert rows["600519"].industry == "消费"
        assert rows["00700"].region == "香港"
        assert industry.build_stock_industry_dictionary_from_akshare(db)["skipped"] == 1


def test_news_providers_map_distinct_protocols(monkeypatch):
    from types import SimpleNamespace

    from fundforge.data.providers.baidu.api import news as baidu
    from fundforge.data.providers.cls.api import news as cls
    from fundforge.data.providers.eastmoney.api import news as eastmoney

    response = SimpleNamespace(
        json=lambda: {"ResultCode": "0", "Result": {"content": {"list": [{"title": "百度"}]}}},
        text='ajaxResult={"LivesList":[{"digest":"东财"}]};',
        raise_for_status=lambda: None,
    )
    session = SimpleNamespace(get=lambda *args, **kwargs: response)
    monkeypatch.setattr(baidu, "client", SimpleNamespace(baidu_session=session))
    monkeypatch.setattr(eastmoney, "client", SimpleNamespace(session=session))
    monkeypatch.setattr(
        cls.client, "_get_json", lambda *a, **kw: {"data": {"roll_data": [{"content": "财联社"}]}}
    )
    assert [provider.fetch(1)[0]["title"] for provider in (baidu, eastmoney, cls)] == [
        "百度",
        "东财",
        "财联社",
    ]
