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
        if name != "akshare":  # shared SDK runtime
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
