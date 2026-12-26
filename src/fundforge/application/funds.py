from sqlalchemy import func

from fundforge.core.errors import ServiceError
from fundforge.core.json import _json_loads
from fundforge.data.gateway import fetch_detail
from fundforge.funds.codes import _normalize_fund_code
from fundforge.funds.industry import _build_fund_industry_exposure
from fundforge.infrastructure.database.models import (
    FundBasicInfo,
    FundRiskMetrics,
    FundScreeningRank,
    FundTrend,
    FundWatchlist,
)


def get_fund_industry_exposure(db, fund_code, force_refresh):
    """Return industry exposure inferred from a fund's top stock holdings."""
    result = _build_fund_industry_exposure(db, fund_code, force_refresh=force_refresh)
    if result is None:
        raise ServiceError(
            {
                "success": False,
                "error": "No portfolio data found for this fund. Open the fund detail once to fetch holdings first.",
            },
            404,
        )

    try:
        db.commit()
    except Exception as exc:
        print(f"industry exposure commit failed: {exc}")
        db.rollback()

    return {
        "success": True,
        "data": result,
    }


def get_fund_basic(db, fund_code):
    """获取基金基础信息 实时调用API"""
    fund_code = _normalize_fund_code(fund_code)
    if not fund_code:
        raise ServiceError({"error": "Fund code is required"}, 400)
    fund_data = fetch_detail(fund_code)
    if fund_data and fund_data.get('basic_info'):
        result = {**fund_data.get('basic_info', {}), **fund_data.get('performance', {})}
        return result

    basic = db.query(FundBasicInfo).filter(FundBasicInfo.fund_code == fund_code).first()
    if basic:
        basic_info = _json_loads(basic.basic_json, {})
        performance = _json_loads(basic.performance_json, {})
        return {**basic_info, **performance}

    raise ServiceError({"error": "Fund basic info not found"}, 404)


def get_fund_trend(db, fund_code):
    """获取基金走势数据 实时调用API"""
    fund_code = _normalize_fund_code(fund_code)
    if not fund_code:
        raise ServiceError({"error": "Fund code is required"}, 400)

    fund_data = fetch_detail(fund_code)
    if fund_data and 'net_worth_trend' in fund_data:
        return {
            "net_worth_trend": fund_data['net_worth_trend'],
            "accumulated_net_worth": fund_data.get('accumulated_net_worth', []),
        }

    trend = db.query(FundTrend).filter(FundTrend.fund_code == fund_code).first()
    if trend:
        return {
            "net_worth_trend": _json_loads(trend.net_worth_trend_json, []),
            "accumulated_net_worth": _json_loads(trend.accumulated_net_worth_json, []),
        }

    raise ServiceError({"error": "Fund trend data not found"}, 404)


def get_fund_data_versions(db, fund_code):
    fund_code = _normalize_fund_code(fund_code)
    """
    获取单只基金各数据源的版本时间
    用于前端检测数据一致性
    """

    basic = db.query(FundBasicInfo).filter(FundBasicInfo.fund_code == fund_code).first()
    trend = db.query(FundTrend).filter(FundTrend.fund_code == fund_code).first()
    risk = db.query(FundRiskMetrics).filter(FundRiskMetrics.fund_code == fund_code).first()
    rank = db.query(FundScreeningRank).filter(FundScreeningRank.fund_code == fund_code).first()

    return {
        'fund_code': fund_code,
        'basic_info': {
            'exists': basic is not None,
            'updated_time': basic.updated_time.isoformat() if basic and basic.updated_time else None,
        },
        'trend': {
            'exists': trend is not None,
            'updated_time': trend.updated_time.isoformat() if trend and trend.updated_time else None,
        },
        'risk_metrics': {
            'exists': risk is not None,
            'updated_time': risk.updated_time.isoformat() if risk and risk.updated_time else None,
            'has_valid_data': risk.sharpe_ratio_1y is not None if risk else False,
        },
        'screening_rank': {
            'exists': rank is not None,
            'updated_time': rank.updated_time.isoformat() if rank and rank.updated_time else None,
            'pass_4433': (rank.pass_4433 == 1) if rank else None,
        },
    }


def get_data_stats(db):
    """获取数据库统计信息"""

    stats = {
        'fund_basic_info': db.query(FundBasicInfo).count(),
        'fund_trend': db.query(FundTrend).count(),
        'fund_risk_metrics': db.query(FundRiskMetrics)
        .filter(FundRiskMetrics.sharpe_ratio_1y.isnot(None))
        .count(),
        'fund_screening_rank': db.query(FundScreeningRank).count(),
        'fund_watchlist': db.query(FundWatchlist).count(),
        'pass_4433_count': db.query(FundScreeningRank).filter(FundScreeningRank.pass_4433 == 1).count(),
    }

    # 按类型统计
    type_stats = (
        db.query(FundBasicInfo.fund_type, func.count(FundBasicInfo.fund_code))
        .group_by(FundBasicInfo.fund_type)
        .all()
    )

    stats['by_type'] = {t: c for t, c in type_stats if t}

    return stats
