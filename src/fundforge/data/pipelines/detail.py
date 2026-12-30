from fundforge.analytics.risk import fund_risk
from fundforge.core.errors import ServiceError
from fundforge.core.fund_codes import normalize_fund_code
from fundforge.core.json import _json_dumps
from fundforge.data.cache.fund_cache import save_sections
from fundforge.data.cache.snapshots import latest_report, save_snapshot
from fundforge.data.funds.detail_sources import detail_mode
from fundforge.data.gateway import gateway
from fundforge.data.pipelines.fund_storage import _build_cached_response, _save_risk_metrics
from fundforge.data.pipelines.industry import _sync_fund_industry_response
from fundforge.data.pipelines.valuation import _sync_latest_official_nav, _upsert_fund_estimate
from fundforge.infrastructure.database.models import FundPortfolio


def load_detail(db, fund_code: str, source: str = "") -> dict:
    code = normalize_fund_code(fund_code)
    if not code:
        raise ServiceError({"error": "Fund code is required"}, 400)

    detail = gateway.fetch_detail(code, source)
    if not detail:
        mode = detail_mode(source)
        cached = latest_report(db, code, mode) if mode in ("ths", "integrated") else None
        if cached:
            cached["_data_source"].update(used="cache", fallback=True)
            cached["risk_metrics"] = fund_risk(cached.get("net_worth_trend"))
            return cached
        detail = None if mode == "ths" else _build_cached_response(db, code)
        if not detail:
            raise ServiceError({"error": "Fund not found"}, 404)
        detail["_data_source"] = {"mode": "cache", "used": "cache", "fallback": True}
        detail["risk_metrics"] = fund_risk(detail.get("net_worth_trend")) or {}
        tag_source = "cached_response"
    elif detail["_data_source"].get("used") in ("legacy", "ths", "eastmoney", "csrc"):
        _store_detail(db, code, detail)
        return save_snapshot(db, code, detail)
    else:
        tag_source = (
            "auto_data_service_detail" if detail["_data_source"]["mode"] == "auto" else "data_service_detail"
        )

    detail = _sync_fund_industry_response(db, code, detail, source=tag_source)
    return save_snapshot(db, code, detail)


def _store_detail(db, fund_code, fund_data):
    save_sections(db, fund_code, fund_data)
    estimate = fund_data.get("realtime_estimate", {})
    fund_data = _sync_fund_industry_response(db, fund_code, fund_data, source="fund_detail")
    portfolio = fund_data.get("portfolio", {})
    estimate_result = _upsert_fund_estimate(
        db,
        fund_code,
        name=estimate.get("name"),
        net_worth=estimate.get("net_worth"),
        net_worth_date=estimate.get("net_worth_date"),
        estimate_value=estimate.get("estimate_value"),
        estimate_change=estimate.get("estimate_change"),
        estimate_time=estimate.get("estimate_time"),
    )
    if fund_data["_data_source"]["mode"] not in ("integrated", "ths"):
        estimate_result = _sync_latest_official_nav(db, fund_code, estimate_result)
    if isinstance(estimate_result, dict) and "money_market" not in fund_data:
        fund_data["realtime_estimate"] = {
            **estimate,
            "net_worth": estimate_result.get("net_worth"),
            "net_worth_date": estimate_result.get("net_worth_date"),
            "estimate_value": estimate_result.get("estimate_value"),
            "estimate_change": estimate_result.get("estimate_change"),
            "estimate_time": estimate_result.get("estimate_time"),
        }

    portfolio_record = db.query(FundPortfolio).filter(FundPortfolio.fund_code == fund_code).first()
    has_positions = any(portfolio.get(k) for k in ("stock_codes", "bond_codes", "fund_codes"))
    if has_positions and portfolio_record:
        portfolio_record.stock_codes_json = _json_dumps(portfolio.get("stock_codes", []))
        portfolio_record.bond_codes_json = _json_dumps(portfolio.get("bond_codes", []))
        portfolio_record.stock_codes_new_json = _json_dumps(portfolio.get("stock_codes_new", []))
        portfolio_record.bond_codes_new_json = _json_dumps(portfolio.get("bond_codes_new", []))
    elif has_positions:
        portfolio_record = FundPortfolio(
            fund_code=fund_code,
            stock_codes_json=_json_dumps(portfolio.get("stock_codes", [])),
            bond_codes_json=_json_dumps(portfolio.get("bond_codes", [])),
            stock_codes_new_json=_json_dumps(portfolio.get("stock_codes_new", [])),
            bond_codes_new_json=_json_dumps(portfolio.get("bond_codes_new", [])),
        )
        db.add(portfolio_record)

    # 【数据一致性】同时更新风险指标，确保详情和对比数据统一
    net_worth_trend = fund_data.get("net_worth_trend", [])
    if net_worth_trend and len(net_worth_trend) >= 30:
        risk_metrics = fund_risk(net_worth_trend)
        if risk_metrics:
            _save_risk_metrics(db, fund_code, risk_metrics)
            # 将风险指标也附加到返回数据中
            fund_data["risk_metrics"] = risk_metrics
