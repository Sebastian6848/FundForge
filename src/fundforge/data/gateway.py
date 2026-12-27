import os
import re
from datetime import date

from fundforge.core.errors import ServiceError
from fundforge.core.json import _json_loads
from fundforge.data.cache.snapshots import read_snapshot
from fundforge.data.cleaning.series import bounds, invalid, select, series
from fundforge.data.funds import etf, fund_rankings, fund_research, nav
from fundforge.data.funds.search import search
from fundforge.data.markets import overview
from fundforge.data.markets.market import MarketGateway
from fundforge.data.providers.data_bridge.api import DataServiceError, references
from fundforge.data.providers.data_bridge.api import fund_detail as _get_fund_detail_from_data_service
from fundforge.data.providers.data_bridge.api import screening_snapshot as bridge_screening_snapshot
from fundforge.data.providers.eastmoney.api import fund_api
from fundforge.funds.codes import _normalize_fund_code
from fundforge.infrastructure.cache.fund_list import get_fund_list_cache
from fundforge.infrastructure.database.models import FundBasicInfo, FundTrend


def _validate_data_service_fund_quality(mapped_data: dict):
    """Quality gate for DataService-mapped fund detail.

    Returns (passed: bool, issues: list[str]).
    Checks that critical fields exist and have meaningful data.
    """
    issues = []

    # 1. basic_info
    bi = mapped_data.get("basic_info", {}) or {}
    if not bi.get("fund_code"):
        issues.append("basic_info.fund_code missing")
    if not bi.get("fund_name"):
        issues.append("basic_info.fund_name missing")

    # 2. realtime_estimate
    est = mapped_data.get("realtime_estimate", {}) or {}
    if not est or est.get("missing"):
        issues.append("realtime_estimate missing")

    # 3. net_worth_trend non-empty
    nw = mapped_data.get("net_worth_trend", [])
    if not isinstance(nw, list) or len(nw) == 0:
        issues.append("net_worth_trend empty")

    # 4. portfolio stock_codes non-empty
    pf = mapped_data.get("portfolio", {}) or {}
    sc = pf.get("stock_codes", []) if isinstance(pf, dict) else []
    if not isinstance(sc, list) or len(sc) == 0:
        issues.append("portfolio.stock_codes empty")

    # 5. risk_metrics has at least some values
    rm = mapped_data.get("risk_metrics", {}) or {}
    rm_values = sum(1 for v in rm.values() if v is not None) if isinstance(rm, dict) else 0
    if rm_values == 0:
        issues.append("risk_metrics has no valid values")

    # 6. performance has core return fields
    perf = mapped_data.get("performance", {}) or {}
    has_perf = any(
        perf.get(k) is not None
        for k in ("1_year_return", "1_month_return", "3_month_return", "6_month_return")
    )
    if not has_perf:
        issues.append("performance missing core return fields")

    # 7. asset_allocation present
    aa = mapped_data.get("asset_allocation", {}) or {}
    if not aa or aa.get("missing"):
        issues.append("asset_allocation missing")

    passed = len(issues) == 0
    return passed, issues


def _try_data_service_fund_detail(fund_code: str):
    """Try DataService detail; return (mapped_data, quality_passed, issues) or None."""
    try:
        mapped = _get_fund_detail_from_data_service(fund_code)
        if mapped.get("net_worth_trend"):
            mapped["net_worth_trend"] = series(mapped["net_worth_trend"], nav=True)
        passed, issues = _validate_data_service_fund_quality(mapped)
        if (mapped.get("basic_info") or {}).get("fund_code") not in (None, "", fund_code):
            passed = False
            issues.append("basic_info.fund_code mismatch")
        return mapped, passed, issues
    except DataServiceError as e:
        print(f"auto mode: DataService failed for {fund_code}, fallback to legacy: {e}")
        return None
    except Exception as e:
        print(f"auto mode: unexpected error for {fund_code}, fallback to legacy: {e}")
        return None


def detail_mode(source):
    return (source.strip() or (os.getenv("FUND_DEFAULT_SOURCE") or "").strip() or "integrated").lower()


def _fetch_detail(code: str, source: str = "") -> dict | None:
    """Select the integrated report or an explicitly requested legacy route."""
    mode = detail_mode(source)
    if mode in ("integrated", "ths"):
        return fund_research.integrated_detail(code, fund_api.get_fund_data, mode)
    if mode == "data_service":
        try:
            return _get_fund_detail_from_data_service(code)
        except DataServiceError as exc:
            raise ServiceError({"error": str(exc), "code": exc.code}, exc.status_code) from exc

    metadata = {"mode": mode, "used": "legacy", "fallback": False}
    if mode == "auto":
        attempt = _try_data_service_fund_detail(code)
        mapped, passed, issues = attempt or (None, False, ["DataService unavailable"])
        metadata.update(quality_passed=passed, quality_issues=issues)
        if passed:
            mapped["_data_source"] = dict(metadata, used="data_service")
            return mapped
        metadata["fallback"] = True
    elif mode != "legacy":
        raise ServiceError(
            {
                "success": False,
                "error": "Invalid source. Use integrated, ths, legacy, data_service, or auto.",
            },
            400,
        )

    detail = fund_api.get_fund_data(code)
    if detail:
        detail["_data_source"] = metadata
    return detail


class DataGateway(MarketGateway):
    """Shared Python data API. A supplied session belongs to the caller."""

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

        return _refresh_single_fund_estimate(db, _normalize_fund_code(code))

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
        code = _normalize_fund_code(code)
        if not re.fullmatch("[0-9]{6}", code):
            raise invalid("Invalid fund code")
        detail = _fetch_detail(code, source)
        if detail:
            identity = (detail.get("basic_info") or {}).get("fund_code")
            if identity and _normalize_fund_code(identity) != code:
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
        code = _normalize_fund_code(code)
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
        code = _normalize_fund_code(code)
        detail = self.fetch_detail(code)
        if detail and detail.get("basic_info"):
            return {**detail["basic_info"], **detail.get("performance", {})}
        basic = db.query(FundBasicInfo).filter_by(fund_code=code).first()
        if basic:
            return {**_json_loads(basic.basic_json, {}), **_json_loads(basic.performance_json, {})}
        raise ServiceError({"error": "Fund basic info not found"}, 404)

    def fund_trend(self, db, code):
        code = _normalize_fund_code(code)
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

    @staticmethod
    def screening_snapshot(type_code):
        try:
            result = bridge_screening_snapshot(type_code)
            if result.get("items"):
                return result
        except (DataServiceError, KeyError, TypeError, AttributeError):
            pass
        return fund_rankings.screening_fallback(type_code)


gateway = DataGateway()
