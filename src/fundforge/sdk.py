"""In-process entry points shared by scripts and research tools."""

from collections.abc import Callable, Iterable
from datetime import date

from sqlalchemy.orm import Session

from fundforge.analytics.risk import calculate_risk_metrics
from fundforge.backtesting.service import run_backtest
from fundforge.data.gateway import gateway
from fundforge.data.cache.snapshots import read_snapshot
from fundforge.funds.codes import _normalize_fund_code
from fundforge.infrastructure.database.session import SessionLocal, init_db
from fundforge.screening.engine import screen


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
    kline = staticmethod(gateway.kline)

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

    def research_dashboard(self, limit: int = 5, etf_limit: int = 80) -> dict:
        from fundforge.application.research import get_research_dashboard

        with self.sessions() as db:
            return get_research_dashboard(db, limit, etf_limit)

    def snapshot(self, fund_code: str, snapshot_id: str) -> dict:
        with self.sessions() as db:
            return read_snapshot(db, _normalize_fund_code(fund_code), snapshot_id)

    def screen(
        self,
        *,
        filters: dict | None = None,
        strategy: str | None = None,
        page: int = 1,
        page_size: int = 20,
        sort_by: str = 'sharpe_ratio_1y',
        sort_order: str = 'desc',
    ) -> dict:
        with self.sessions() as db:
            return screen(
                db,
                {
                    'filters': filters or {},
                    'strategy': strategy,
                    'page': page,
                    'page_size': page_size,
                    'sort_by': sort_by,
                    'sort_order': sort_order,
                },
            )

    def compare(self, fund_codes: Iterable[str], *, refresh: bool = False) -> dict:
        if isinstance(fund_codes, str):
            raise TypeError('Pass a sequence of fund codes')
        with self.sessions() as db:
            return {
                code: self.data.compare_data(db, code, refresh)
                for code in dict.fromkeys(map(_normalize_fund_code, fund_codes))
            }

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
                    'fund_code': _normalize_fund_code(fund_code),
                    'start_date': start_date,
                    'end_date': end_date,
                    'strategy_type': strategy_type,
                    'capital': capital,
                    'fee_rate': fee_rate,
                    'params': params or {},
                    'snapshot_id': snapshot_id,
                },
            )

    @staticmethod
    def risk_metrics(points: list[dict], *, as_of: date | None = None) -> dict | None:
        return calculate_risk_metrics(points, as_of=as_of)
