"""Optional local stdio transport for the same research functions as the SDK."""

import sys
from contextlib import asynccontextmanager, redirect_stdout

from mcp.server.fastmcp import FastMCP

from fundforge.sdk import FundForge


@asynccontextmanager
async def _lifespan(server):
    # The transport has captured stdout. Reserve it exclusively for JSON-RPC.
    with redirect_stdout(sys.stderr):
        yield {}


def create_server(sdk: FundForge):
    server = FastMCP("FundForge", lifespan=_lifespan)
    server.add_tool(
        sdk.search_stocks, description="Search stocks by name or ticker and return exchange-specific symbols."
    )
    server.add_tool(
        sdk.search, name="search_funds", description="Search Chinese mutual funds by name or code."
    )
    server.add_tool(
        sdk.get_detail, name="fund_detail", description="Load a fund and capture its research snapshot."
    )
    server.add_tool(
        sdk.quote,
        description="Latest quote. Check kind and as_of for delayed or daily data. Volume in shares.",
    )
    server.add_tool(
        sdk.kline, description="OHLCV with inclusive dates. Volume in shares. Adjust can be qfq, none or hfq."
    )
    server.add_tool(sdk.stock_intraday)
    server.add_tool(sdk.company_profile, description="Company profile by listed symbol.")
    server.add_tool(
        sdk.financial_statements,
        description="Annual, quarterly or cumulative ytd financial statements in reported currency units. Limit 1-20.",
    )
    server.add_tool(
        sdk.valuation,
        description="Current valuation multiples, market capitalization and dividend yield in percent.",
    )
    server.add_tool(sdk.dividends, description="Cash dividends per share by inclusive ex-date range.")
    server.add_tool(
        sdk.stock_detail,
        description="Quote, company, valuation, dividends and financial statements. Check missing sections and individual sources.",
    )
    server.add_tool(
        sdk.filings,
        name="fund_filings",
        description="CSRC public fund disclosures, recent share-class NAV and original PDF links. Not a full NAV history.",
    )
    server.add_tool(
        sdk.holdings,
        name="fund_holdings",
        description="Reported stocks, bonds, underlying funds, industries and allocation. Optional exact report_date.",
    )
    server.add_tool(
        sdk.rankings,
        name="fund_rankings",
        description="Fund ranking page. Categories all/gp/hh/zq/zs/qdii/lof/fof. Period 1m/3m/6m/1y/2y/3y/ytd/since.",
    )
    server.add_tool(
        sdk.qdii, name="qdii", description="Public Jisilu QDII quotes and premiums. Groups A or E."
    )
    server.add_tool(
        sdk.institutional_holdings,
        description="CNInfo quarter-end stock or industry coverage across funds, sorted by fund count.",
    )
    server.add_tool(
        sdk.research_dashboard, description="Fetch online fund rankings, theme statistics and ETF quotes."
    )
    server.add_tool(
        sdk.backtest, description="Backtest a fund on historical unit NAV, optionally from a fixed snapshot."
    )

    server.add_tool(
        sdk.nav_history,
        description="Historical unit NAV over an inclusive date range, optionally from a fixed snapshot.",
    )

    @server.tool()
    def compare(fund_codes: list[str]) -> dict:
        """Compare funds using the local cache when fresh."""
        return sdk.compare(fund_codes)

    server.add_tool(
        sdk.market_pulse,
        name="market_pulse",
        description="Five A-share sessions, limit pools, industry rotation and latest order flow. Null means unavailable.",
    )
    server.add_tool(sdk.market_sessions, name="market_sessions")
    server.add_tool(
        sdk.world_market,
        name="world_market",
        description="Index quotes and charts by region: asia, us, europe, macro.",
    )
    server.add_tool(
        sdk.stock_overview, name="stock_overview", description="A shares by cap or gain. Exchange all/sh/sz/bj, page size 20/50/100."
    )
    server.add_tool(
        sdk.market_heatmap, name="market_heatmap", description="Sector heatmap for cn, sp500 or adr."
    )
    server.add_tool(
        sdk.market_trends,
        name="market_trends",
        description="Daily series for cn, indices, metals, energy or crops.",
    )
    server.add_tool(sdk.world_news, name="world_news")
    server.add_tool(sdk.market_overview, name="market_overview")
    server.add_tool(sdk.news, name="news")
    server.add_tool(sdk.sectors, name="sectors")
    server.add_tool(sdk.constituents, name="constituents")
    server.add_tool(sdk.market_index, name="market_index")
    server.add_tool(sdk.gold, name="gold")
    server.add_tool(sdk.gold_history, name="gold_history")
    server.add_tool(sdk.trading_volume, name="trading_volume")
    server.add_tool(sdk.intraday, name="intraday")
    server.add_tool(sdk.fund_estimate, name="fund_estimate")
    server.add_tool(sdk.update_watchlist)
    server.add_tool(
        sdk.watchlist, name="watchlist", description="List grouped watchlist funds and estimates."
    )
    server.add_tool(
        sdk.list_ledgers,
        name="list_ledgers",
        description="List local CNY books, positions and revision numbers.",
    )
    server.add_tool(sdk.save_ledger, name="save_ledger")
    server.add_tool(sdk.analyze_ledger, name="analyze_ledger")
    server.add_tool(sdk.get_transactions, name="get_transactions")
    server.add_tool(sdk.record_transaction, name="record_transaction")
    server.add_tool(sdk.analyze_portfolio_performance, name="analyze_portfolio_performance")
    server.add_tool(sdk.calculate_twr, name="calculate_twr")
    server.add_tool(sdk.calculate_xirr, name="calculate_xirr")
    server.add_tool(sdk.ranking_overlap, name="ranking_overlap")
    server.add_tool(sdk.analyze_fund_risk, name="analyze_fund_risk")
    server.add_tool(sdk.stress_test_portfolio, name="stress_test_portfolio")
    server.add_tool(sdk.analyze_performance, name="analyze_performance")
    server.add_tool(sdk.analyze_drawdowns, name="analyze_drawdowns")
    server.add_tool(sdk.analyze_tail_risk, name="analyze_tail_risk")
    server.add_tool(sdk.analyze_benchmark, name="analyze_benchmark")
    server.add_tool(sdk.analyze_diversification, name="analyze_diversification")
    server.add_tool(sdk.risk_metrics, name="risk_metrics")
    server.add_tool(sdk.snapshot, name="snapshot")
    return server


def main():
    with redirect_stdout(sys.stderr):
        server = create_server(FundForge())
    server.run(transport="stdio")
