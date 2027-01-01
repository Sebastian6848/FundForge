import os
import re
from datetime import date

from fundforge.core.errors import ServiceError
from fundforge.core.fund_codes import normalize_fund_code
from fundforge.core.json import _json_loads
from fundforge.data.cache.snapshots import read_snapshot
from fundforge.data.cleaning.series import bounds, invalid, select, series
from fundforge.data.funds import detail_sources, estimates, etf, fund_rankings, fund_research, nav
from fundforge.data.funds.search import search
from fundforge.data.markets import overview
from fundforge.data.markets.indicators import research_series
from fundforge.data.markets.market import MarketGateway
from fundforge.data.markets.pulse import market_pulse
from fundforge.data.providers.data_bridge.api import references
from fundforge.infrastructure.cache.fund_list import get_fund_list_cache
from fundforge.infrastructure.database.models import FundBasicInfo, FundTrend


class DataGateway(MarketGateway):
    """Shared Python data API. A supplied session belongs to the caller."""

    fund_session = staticmethod(estimates.fund_session)
    market_pulse = staticmethod(market_pulse)

    @staticmethod
    def fund_estimate(code: str):
        return estimates.ledger_quote(fund_research.fund_code(code))

    def fund_quote(self, code: str, session=None):
        return estimates.resolve_quote(self.fund_estimate(code) or {}, session or self.fund_session())

    research_series = staticmethod(research_series)
    rankings = staticmethod(fund_rankings.rankings)
    filings = staticmethod(fund_research.filings)
    qdii = staticmethod(fund_research.qdii)
    institutional_holdings = staticmethod(fund_research.institutional_holdings)
    sector_rows = staticmethod(overview.sector_rows)
    etf_quotes = staticmethod(etf.etf_quotes)
    etf_performance = staticmethod(etf.etf_performance)

    @staticmethod
    def holdings(code: str, report_date: str = "", source: str = "auto", *, db=None) -> dict:
        from fundforge.data.cache.disclosures import load_holdings

        if db is not None:
            return load_holdings(db, code, report_date, source)
        from fundforge.infrastructure.database.session import SessionLocal, init_db

        init_db()
        with SessionLocal.begin() as session:
            return load_holdings(session, code, report_date, source)

    @staticmethod
    def refresh_estimate(db, code):
        from fundforge.data.pipelines.valuation import _refresh_single_fund_estimate

        return _refresh_single_fund_estimate(db, normalize_fund_code(code))

    @staticmethod
    def compare_data(db, code, refresh=False):
        from fundforge.data.pipelines.comparison import compare_data

        return compare_data(db, code, refresh)

    search = staticmethod(search)

    @staticmethod
    def search_status():
        return get_fund_list_cache().get_status()

    @staticmethod
    def update_search():
        return get_fund_list_cache().update_from_api()

    @staticmethod
    def fund_list(*, cached_only=False):
        return get_fund_list_cache(cached_only=cached_only).fund_list

    @staticmethod
    def fetch_detail(code, source=""):
        code = normalize_fund_code(code)
        if not re.fullmatch("[0-9]{6}", code):
            raise invalid("Invalid fund code")
        detail = detail_sources.fetch_detail(code, source)
        if detail:
            identity = (detail.get("basic_info") or {}).get("fund_code")
            if identity and normalize_fund_code(identity) != code:
                raise ServiceError({"error": "Fund code mismatch"}, 502)
            if detail.get("net_worth_trend"):
                detail["net_worth_trend"] = series(detail["net_worth_trend"], nav=True)
        return detail

    @staticmethod
    def fund_detail(code: str, source: str = "", *, db=None):
        from fundforge.data.pipelines.detail import load_detail

        if db is None:
            from fundforge.infrastructure.database.session import SessionLocal, init_db

            init_db()
            with SessionLocal() as session:
                return load_detail(session, code, source)
        return load_detail(db, code, source)

    @staticmethod
    def nav_history(
        code: str, start_date: str = "", end_date: str = "", *, db=None, minimum=1, snapshot_id=None
    ) -> dict:
        code = normalize_fund_code(code)
        if not re.fullmatch("[0-9]{6}", code):
            raise invalid("Invalid fund code")
        start, end = bounds(start_date, end_date)

        def normalize(rows):
            return series(rows, start, end, nav=True)

        if snapshot_id and db is None:
            from fundforge.infrastructure.database.session import SessionLocal, init_db

            init_db()
            with SessionLocal() as session:
                return DataGateway.nav_history(
                    code, start, end, db=session, snapshot_id=snapshot_id, minimum=minimum
                )
        if snapshot_id:
            detail = read_snapshot(db, code, snapshot_id)
            return select(
                [
                    (
                        "snapshot",
                        lambda: (
                            []
                            if detail.get("money_market")
                            else nav.with_cumulative(
                                detail["net_worth_trend"], detail.get("accumulated_net_worth")
                            )
                        ),
                    )
                ],
                normalize,
                minimum,
            )
        sources = []
        if db is not None:
            basic = db.query(FundBasicInfo).filter_by(fund_code=code).first()
            if basic and (basic.is_hb in (True, "true", "1") or "货币" in (basic.fund_type or "")):
                return select([], normalize, minimum)

            def local():
                trend = db.query(FundTrend).filter_by(fund_code=code).first()
                if not trend:
                    return []
                return nav.with_cumulative(
                    _json_loads(trend.net_worth_trend_json, []),
                    _json_loads(trend.accumulated_net_worth_json, []),
                )

            sources.append(("database", local))
        sources.append(("data_service", lambda: nav.bridge_nav(code, start, end)))
        sources.append(("ths", lambda: nav.ths_nav(code)))
        if os.getenv("TUSHARE_TOKEN"):
            sources.append(("tushare", lambda: nav.tushare_nav(code, start, end)))
        # Both direct history and AKShare use Eastmoney. Pick one adapter per request.

        short_range = start and end and (date.fromisoformat(end) - date.fromisoformat(start)).days < 1000
        if short_range or (start and end and os.getenv("DISABLE_AKSHARE_FALLBACK") == "1"):
            sources.append(("eastmoney", lambda: nav.eastmoney_nav(code, start, end)))
        elif os.getenv("DISABLE_AKSHARE_FALLBACK") != "1":
            sources.append(("akshare", lambda: nav.akshare_nav(code)))
        result = select(sources, normalize, minimum)
        result["upstream"] = {"akshare": "eastmoney", "data_service": "data_bridge"}.get(
            result["source"], result["source"]
        )
        return result

    def fund_basic(self, db, code):
        code = normalize_fund_code(code)
        detail = self.fetch_detail(code)
        if detail and detail.get("basic_info"):
            return {**detail["basic_info"], **detail.get("performance", {})}
        basic = db.query(FundBasicInfo).filter_by(fund_code=code).first()
        if basic:
            return {**_json_loads(basic.basic_json, {}), **_json_loads(basic.performance_json, {})}
        raise ServiceError({"error": "Fund basic info not found"}, 404)

    def fund_trend(self, db, code):
        code = normalize_fund_code(code)
        detail = self.fetch_detail(code)
        if detail and detail.get("net_worth_trend"):
            return {
                "net_worth_trend": detail["net_worth_trend"],
                "accumulated_net_worth": detail.get("accumulated_net_worth", []),
            }
        result = self.nav_history(code, db=db)
        if not result["success"]:
            raise ServiceError({"error": "Fund trend data not found"}, 404)
        accumulated = self.accumulated_nav(db, code) if result["source"] == "database" else []
        return {"net_worth_trend": result["data"], "accumulated_net_worth": accumulated}

    @staticmethod
    def accumulated_nav(db, code):
        trend = db.query(FundTrend).filter_by(fund_code=code).first()
        return _json_loads(trend.accumulated_net_worth_json, []) if trend else []

    @staticmethod
    def stock_references(codes, timeout=4):
        return references(codes, timeout)


gateway = DataGateway()
