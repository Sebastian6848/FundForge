"""Run with uv run --frozen --extra mcp pytest tests/test_mcp.py."""

import asyncio
import os
import sys
from pathlib import Path

import pytest


def test_stdio_round_trip(tmp_path):
    mcp = pytest.importorskip("mcp")
    from mcp.client.stdio import stdio_client

    async def check():
        parameters = mcp.StdioServerParameters(
            command=sys.executable,
            args=["-c", (
                "from fundforge.data.gateway import gateway; "
                "gateway.rankings = lambda *a, **kw: dict(data=[], source=None); "
                "gateway.etf_quotes = lambda limit: []; "
                "from fundforge.mcp_server import main; main()"
            )],
            env={
                **os.environ,
                "FUNDFORGE_HOME": str(tmp_path),
                "FUNDFORGE_DATABASE_URL": "sqlite:///" + str(Path(tmp_path) / "research.db"),
            },
        )
        async with (
            stdio_client(parameters) as (reader, writer),
            mcp.ClientSession(reader, writer) as session,
        ):
            await session.initialize()
            names = {tool.name for tool in (await session.list_tools()).tools}
            assert {
                "search_stocks",
                "search_funds",
                "fund_detail",
                "nav_history",
                "fund_filings",
                "fund_holdings",
                "fund_rankings",
                "qdii",
                "institutional_holdings",
                "company_profile",
                "financial_statements",
                "valuation",
                "dividends",
                "stock_detail",
                "quote",
                "stock_intraday",
                "kline",
                "compare",
                "backtest",
                "market_pulse",
                "market_sessions",
                "world_market",
                "market_heatmap",
                "market_trends",
                "world_news",
                "market_overview",
                "news",
                "sectors",
                "constituents",
                "market_index",
                "gold",
                "gold_history",
                "trading_volume",
                "intraday",
                "fund_estimate",
                "watchlist",
                "update_watchlist",
                "list_ledgers",
                "save_ledger",
                "analyze_ledger",
                "ranking_overlap",
                "risk_metrics",
                "snapshot",
                "research_dashboard",
            } == names
            result = await session.call_tool("research_dashboard", {})
            assert not result.isError and "market_stats" in result.content[0].text

            created = await session.call_tool("save_ledger", {"name": "test", "positions": []})
            assert not created.isError
            book = await session.call_tool("analyze_ledger", {"ledger_id": 1})
            assert not book.isError and "exposure" in book.content[0].text

            invalid = await session.call_tool("financial_statements", {"code": "AAPL", "limit": 0})
            assert invalid.isError and "limit" in invalid.content[0].text

    asyncio.run(asyncio.wait_for(check(), timeout=20))
