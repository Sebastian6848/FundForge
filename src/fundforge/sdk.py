"""In-process entry points shared by scripts and research tools."""

from collections.abc import Callable, Iterable
from datetime import date

from sqlalchemy.orm import Session

from fundforge.analytics import account
from fundforge.analytics.comparison import peer_group
from fundforge.analytics.risk import calculate_risk_metrics, disclosures, relative, reports
from fundforge.application.comparison import compare_peers
from fundforge.backtesting.service import run_backtest
from fundforge.core.fund_codes import normalize_fund_code
from fundforge.data.cache.snapshots import read_snapshot
from fundforge.data.gateway import gateway
from fundforge.infrastructure.database.session import SessionLocal, init_db


class FundForge:
    """Use a dedicated session per call. Pass a factory to use an isolated database."""

    def __init__(self, session_factory: Callable[[], Session] | None = None):
        if session_factory is None:
            init_db()
        self.sessions = session_factory or SessionLocal

    data = gateway
    search = staticmethod(gateway.search)
    rankings = staticmethod(gateway.rankings)
    filings = staticmethod(gateway.filings)
    qdii = staticmethod(gateway.qdii)
    institutional_holdings = staticmethod(gateway.institutional_holdings)
    search_stocks = staticmethod(gateway.search_stocks)
    company_profile = staticmethod(gateway.company_profile)
    financial_statements = staticmethod(gateway.financial_statements)
    valuation = staticmethod(gateway.valuation)
    dividends = staticmethod(gateway.dividends)
    stock_detail = staticmethod(gateway.stock_detail)
    quote = staticmethod(gateway.quote)
    stock_intraday = staticmethod(gateway.stock_intraday)
    kline = staticmethod(gateway.kline)

    market_pulse = staticmethod(gateway.market_pulse)
    research_series = staticmethod(gateway.research_series)
    market_sessions = staticmethod(gateway.market_sessions)
    world_market = staticmethod(gateway.world_market)
    stock_overview = staticmethod(gateway.stock_overview)
    market_heatmap = staticmethod(gateway.market_heatmap)
    market_trends = staticmethod(gateway.market_trends)
    world_news = staticmethod(gateway.world_news)
    market_overview = staticmethod(gateway.market_overview)
    news = staticmethod(gateway.news)
    sectors = staticmethod(gateway.sectors)
    constituents = staticmethod(gateway.constituents)
    market_index = staticmethod(gateway.market_index)
    gold = staticmethod(gateway.gold)
    gold_history = staticmethod(gateway.gold_history)
    trading_volume = staticmethod(gateway.trading_volume)
    intraday = staticmethod(gateway.intraday)

    @staticmethod
    def fund_estimate(code: str) -> dict:
        """Tiantian Fund intraday estimate and published unit NAV."""
        return gateway.fund_estimate(normalize_fund_code(code)) or {}

    def watchlist(self) -> dict:
        from fundforge.portfolio.watchlist import get_watchlist

        with self.sessions() as db:
            return get_watchlist(db)

    def update_watchlist(self, action: str, params: dict) -> dict:
        """With consent, add (fund_code, fund_name), remove (fund_codes), move (fund_code, group_id),
        reorder (order of codes), create_group (name), rename_group (group_id, name),
        delete_group (group_id), reorder_groups (order of IDs), or refresh (empty params).
        """
        from fundforge.core.errors import ServiceError
        from fundforge.portfolio import watchlist

        with self.sessions() as db:
            if action == "add":
                return watchlist.add_to_watchlist(db, params, session_factory=self.sessions)
            if action == "refresh":
                return watchlist.refresh_watchlist_estimates(db)
            if action == "rename_group":
                return watchlist.update_group(db, params["group_id"], params)
            if action == "delete_group":
                return watchlist.delete_group(db, params["group_id"])
            handlers = {
                "remove": watchlist.batch_delete_from_watchlist,
                "move": watchlist.move_fund_to_group,
                "reorder": watchlist.reorder_watchlist,
                "create_group": watchlist.create_group,
                "reorder_groups": watchlist.reorder_groups,
            }
            if action not in handlers:
                raise ServiceError({"error": "Unknown watchlist action"}, 400)
            return handlers[action](db, params)

    def list_ledgers(self) -> dict:
        from fundforge.portfolio.ledgers import list_ledgers

        with self.sessions() as db:
            return list_ledgers(db)

    def save_ledger(self, name: str, positions: list[dict], ledger_id: int = 0, revision: int = 0) -> dict:
        """Create or replace a CNY book with user consent. For replacement supply current ledger_id and revision.
        Each position needs kind (fund/stock/cash), name, units (cash balance for cash),
        six-digit code and unit cost (both omitted for cash). Always submit the full list.
        """
        from fundforge.portfolio.ledgers import save_ledger

        with self.sessions() as db, db.begin():
            return save_ledger(db, name, positions, ledger_id, revision)

    calculate_twr = staticmethod(account.calculate_twr)
    calculate_xirr = staticmethod(account.calculate_xirr)

    def get_transactions(self, ledger_id: int) -> dict:
        """读取指定账本版本、持仓和全部流水，含挂单与撤单。"""
        from fundforge.portfolio.account.journal import read

        with self.sessions() as db:
            return read(db, ledger_id)

    def record_transaction(self, ledger_id: int, revision: int, entry: dict, action: str = "record") -> dict:
        """经用户同意记账。entry 含 id、tradeDate、kind、fundCode、fundName、type、nav、amount（卖用 share）、
        可选 fee 和 cashAccount。fund/stock 买卖用 buy/sell，cash 用 deposit/withdraw/dividend。
        基金可 status=pending。settle 提供 id、tradeDate、nav，cancel 提供 id。
        """
        from fundforge.portfolio.ledgers import fail

        if action not in ("record", "settle", "cancel"):
            fail("未知交易操作")
        return self.write_transactions(ledger_id, revision, action, [entry])

    def write_transactions(self, ledger_id, revision, action, entries, positions=None):
        from fundforge.portfolio.account.journal import write

        with self.sessions() as db, db.begin(), db.no_autoflush:
            return write(db, ledger_id, revision, action, entries, positions)

    def analyze_portfolio_performance(self, ledger_id: int, opening_date: str = "", refresh: bool = True) -> dict:
        """按真实流水重建账户市值、TWR、XIRR 和风险。存在期初余额时需确认首笔交易前的期初日期。"""
        from fundforge.portfolio.account.performance import analyze

        return analyze(self, ledger_id, opening_date, refresh)

    def analyze_ledger(self, ledger_id: int, penetrate: bool = False) -> dict:
        """Value a CNY book. Set penetrate for reported fund stocks and overlapping exposure."""
        from fundforge.portfolio.exposure import analyze

        return analyze(self, ledger_id, penetrate)

    def holdings(self, code: str, report_date: str = "", source: str = "auto") -> dict:
        with self.sessions() as db, db.begin():
            return self.data.holdings(code, report_date, source, db=db)

    def nav_history(
        self, code: str, start_date: str = "", end_date: str = "", snapshot_id: str | None = None
    ) -> dict:
        if snapshot_id:
            with self.sessions() as db:
                return self.data.nav_history(code, start_date, end_date, snapshot_id=snapshot_id, db=db)
        return self.data.nav_history(code, start_date, end_date)

    def get_detail(self, fund_code: str, *, source: str = '') -> dict:
        with self.sessions() as db:
            return self.data.fund_detail(fund_code, source, db=db)

    @staticmethod
    def ranking_overlap(category: str = "gp", period: str = "1m") -> dict:
        from fundforge.application.research import ranking_overlap

        return ranking_overlap(category, period)

    @staticmethod
    def research_dashboard(limit: int = 5, etf_limit: int = 80) -> dict:
        from fundforge.application.research import get_research_dashboard

        return get_research_dashboard(limit, etf_limit)

    def snapshot(self, fund_code: str, snapshot_id: str) -> dict:
        with self.sessions() as db:
            return read_snapshot(db, normalize_fund_code(fund_code), snapshot_id)

    compare_peers = staticmethod(compare_peers)

    def compare(self, fund_codes: Iterable[str], *, refresh: bool = False) -> dict:
        if isinstance(fund_codes, str):
            raise TypeError('Pass a sequence of fund codes')
        with self.sessions() as db:
            details = {
                code: self.data.compare_data(db, code, refresh)
                for code in dict.fromkeys(map(normalize_fund_code, fund_codes))
            }
        if len(details) > 1:
            peer_group((item.get("basic_info") or {}).get("fund_type") for item in details.values())
        return details

    def backtest(
        self,
        fund_code: str,
        start_date: str,
        end_date: str,
        *,
        strategy_type: str = 'fixed_amount',
        capital: float = 10000,
        fee_rate: float = 0.15,
        params: dict | None = None,
        snapshot_id: str | None = None,
    ) -> dict:
        """fee_rate uses percentage points, as in the HTTP API."""
        with self.sessions() as db:
            return run_backtest(
                db,
                {
                    'fund_code': normalize_fund_code(fund_code),
                    'start_date': start_date,
                    'end_date': end_date,
                    'strategy_type': strategy_type,
                    'capital': capital,
                    'fee_rate': fee_rate,
                    'params': params or {},
                    'snapshot_id': snapshot_id,
                },
            )

    analyze_fund_risk = staticmethod(disclosures.analyze_fund_risk)
    stress_test_portfolio = staticmethod(relative.stress_test_portfolio)
    analyze_performance = staticmethod(reports.analyze_performance)
    analyze_drawdowns = staticmethod(reports.analyze_drawdowns)
    analyze_tail_risk = staticmethod(reports.analyze_tail_risk)
    analyze_benchmark = staticmethod(relative.analyze_benchmark)
    analyze_diversification = staticmethod(relative.analyze_diversification)

    @staticmethod
    def risk_metrics(points: list[dict], *, as_of: date | None = None, periods_per_year: int = 252,
                     risk_free_rate: float = .02, target_rate: float = 0., basis: str = "unit") -> dict | None:
        """基金多周期摘要。回撤为正幅度，年利率传小数。负回撤明细请用 analyze_drawdowns。"""
        return calculate_risk_metrics(points, as_of=as_of, periods_per_year=periods_per_year,
                                      risk_free_rate=risk_free_rate, target_rate=target_rate, basis=basis)
