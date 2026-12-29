from datetime import datetime

from sqlalchemy.orm import Session

from fundforge.core.json import _json_loads
from fundforge.data.cache.disclosures import cached_report
from fundforge.data.pipelines.industry import (
    _enhance_portfolio_industries,
    _upsert_fund_industry_tag,
)
from fundforge.data.pipelines.valuation import _estimate_is_after_nav, _value_to_string
from fundforge.infrastructure.database.models import (
    FundBasicInfo,
    FundEstimate,
    FundExtraData,
    FundPortfolio,
    FundRiskMetrics,
    FundTrend,
)


def _build_cached_response(db: Session, fund_code: str):
    basic = db.query(FundBasicInfo).filter(FundBasicInfo.fund_code == fund_code).first()
    trend = db.query(FundTrend).filter(FundTrend.fund_code == fund_code).first()
    estimate = db.query(FundEstimate).filter(FundEstimate.fund_code == fund_code).first()
    portfolio = db.query(FundPortfolio).filter(FundPortfolio.fund_code == fund_code).first()
    extra = db.query(FundExtraData).filter(FundExtraData.fund_code == fund_code).first()

    if not any([basic, trend, estimate, portfolio, extra]):
        return None

    data = {}

    if basic:
        data['basic_info'] = _json_loads(basic.basic_json, {})
        data['performance'] = _json_loads(basic.performance_json, {})

    if trend:
        data['net_worth_trend'] = _json_loads(trend.net_worth_trend_json, [])
        data['accumulated_net_worth'] = _json_loads(trend.accumulated_net_worth_json, [])
        data['position_trend'] = _json_loads(trend.position_trend_json, [])
        data['total_return_trend'] = _json_loads(trend.total_return_trend_json, [])
        data['ranking_trend'] = _json_loads(trend.ranking_trend_json, [])
        data['ranking_percentage'] = _json_loads(trend.ranking_percentage_json, [])
        data['scale_fluctuation'] = _json_loads(trend.scale_fluctuation_json, {})

    if estimate:
        display_estimate_change = estimate.estimate_change
        if _estimate_is_after_nav(estimate.estimate_time, estimate.net_worth_date):
            try:
                estimate_nav = float(estimate.estimate_value)
                official_nav = float(estimate.net_worth)
                if official_nav:
                    display_estimate_change = round((estimate_nav - official_nav) / official_nav * 100, 4)
            except Exception:
                display_estimate_change = estimate.estimate_change

        data['realtime_estimate'] = {
            'name': estimate.name,
            'fund_code': fund_code,
            'net_worth': estimate.net_worth,
            'net_worth_date': estimate.net_worth_date,
            'estimate_value': estimate.estimate_value,
            'estimate_change': _value_to_string(display_estimate_change),
            'estimate_time': estimate.estimate_time,
        }

    report = cached_report(db, fund_code)
    if report:
        data['portfolio'] = _enhance_portfolio_industries(db, report)
        data['fund_industry_tag'] = data['portfolio'].get('industry_tag')
    elif portfolio:
        data['portfolio'] = _enhance_portfolio_industries(
            db,
            {
                'stock_codes': _json_loads(portfolio.stock_codes_json, []),
                'bond_codes': _json_loads(portfolio.bond_codes_json, []),
                'stock_codes_new': _json_loads(portfolio.stock_codes_new_json, []),
                'bond_codes_new': _json_loads(portfolio.bond_codes_new_json, []),
            },
        )
        data['fund_industry_tag'] = data['portfolio'].get('industry_tag')
        _upsert_fund_industry_tag(
            db,
            fund_code,
            data['fund_industry_tag'],
            detail={'source': 'cached_response'},
            unresolved_count=len(data['portfolio'].get('industry_unresolved_codes') or []),
        )

    if extra:
        data['holder_structure'] = _json_loads(extra.holder_structure_json, {})
        data['asset_allocation'] = _json_loads(extra.asset_allocation_json, {})
        data['performance_evaluation'] = _json_loads(extra.performance_evaluation_json, {})
        data['fund_managers'] = _json_loads(extra.fund_managers_json, [])
        data['subscription_redemption'] = _json_loads(extra.subscription_redemption_json, {})
        data['same_type_funds'] = _json_loads(extra.same_type_funds_json, [])

    return data


def is_data_fresh(updated_time, days=7):
    """检查数据是否在指定天数内"""
    if not updated_time:
        return False
    return (datetime.now() - updated_time).days < days


def _save_risk_metrics(db: Session, fund_code: str, risk_metrics: dict):
    """保存风险指标到 FundRiskMetrics 表"""
    if not risk_metrics:
        return

    risk_record = db.query(FundRiskMetrics).filter(FundRiskMetrics.fund_code == fund_code).first()

    if risk_record:
        for key, value in risk_metrics.items():
            if hasattr(risk_record, key):
                setattr(risk_record, key, value)
        risk_record.updated_time = datetime.now()
    else:
        risk_record = FundRiskMetrics(
            fund_code=fund_code, **{k: v for k, v in risk_metrics.items() if hasattr(FundRiskMetrics, k)}
        )
        db.add(risk_record)
