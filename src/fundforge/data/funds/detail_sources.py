"""Select fund detail providers and validate the bridge fallback candidate."""

import logging
import os

from fundforge.core.errors import ServiceError
from fundforge.data.cleaning.series import series
from fundforge.data.funds import fund_research
from fundforge.data.funds.stock_references import enrich_holdings
from fundforge.data.providers.data_bridge.api import DataServiceError
from fundforge.data.providers.data_bridge.api import fund_detail as bridge_detail
from fundforge.data.providers.eastmoney.api import fund_api

logger = logging.getLogger(__name__)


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
        mapped = bridge_detail(fund_code)
        if mapped.get("net_worth_trend"):
            mapped["net_worth_trend"] = series(mapped["net_worth_trend"], nav=True)
        passed, issues = _validate_data_service_fund_quality(mapped)
        if (mapped.get("basic_info") or {}).get("fund_code") not in (None, "", fund_code):
            passed = False
            issues.append("basic_info.fund_code mismatch")
        return mapped, passed, issues
    except DataServiceError as e:
        logger.warning(f"auto mode: DataService failed for {fund_code}, fallback to legacy: {e}")
        return None
    except Exception as e:
        logger.warning(f"auto mode: unexpected error for {fund_code}, fallback to legacy: {e}")
        return None


def detail_mode(source):
    return (source.strip() or (os.getenv("FUND_DEFAULT_SOURCE") or "").strip() or "integrated").lower()


def _eastmoney_detail(code):
    return enrich_holdings(fund_api.get_fund_data(code))


def fetch_detail(code: str, source: str = "") -> dict | None:
    """Select the integrated report or an explicitly requested legacy route."""
    mode = detail_mode(source)
    if mode in ("integrated", "ths"):
        return fund_research.integrated_detail(code, _eastmoney_detail, mode)
    if mode == "data_service":
        try:
            return bridge_detail(code)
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

    detail = _eastmoney_detail(code)
    if detail:
        detail["_data_source"] = metadata
    return detail
