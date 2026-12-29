import logging

from fundforge.analytics.risk import calculate_risk_metrics
from fundforge.core.errors import ServiceError
from fundforge.core.fund_codes import normalize_fund_code
from fundforge.data.cache.fund_cache import save_sections
from fundforge.data.gateway import gateway
from fundforge.data.pipelines.fund_storage import (
    _build_cached_response,
    _save_risk_metrics,
    is_data_fresh,
)
from fundforge.infrastructure.database.models import FundRiskMetrics, FundTrend

logger = logging.getLogger(__name__)


def compare_data(db, fund_code, force_refresh=False):
    """
    获取基金对比数据，优先使用数据库缓存（1周内）
    返回完整的基金详情数据和风险指标

    数据来源（统一）：
    - 基本信息、业绩: FundBasicInfo
    - 走势数据: FundTrend
    - 扩展数据: FundExtraData
    - 风险指标: FundRiskMetrics
    """

    fund_code = normalize_fund_code(fund_code)
    try:
        # 检查缓存数据是否新鲜（1周内）
        trend_record = db.query(FundTrend).filter(FundTrend.fund_code == fund_code).first()
        risk_record = db.query(FundRiskMetrics).filter(FundRiskMetrics.fund_code == fund_code).first()

        use_cache = not force_refresh and trend_record and is_data_fresh(trend_record.updated_time, days=7)

        if use_cache:
            # 使用缓存数据
            data = _build_cached_response(db, fund_code)
            if data:
                # 检查风险指标是否存在且新鲜
                risk_data_valid = (
                    risk_record
                    and is_data_fresh(risk_record.updated_time, days=7)
                    and risk_record.sharpe_ratio_1y is not None
                )

                # 额外检查：如果波动率异常大（>1000%），说明之前计算时受到了脏数据影响，需要重算
                if risk_data_valid and risk_record.volatility_1y and risk_record.volatility_1y > 1000:
                    risk_data_valid = False

                if risk_data_valid:
                    data["risk_metrics"] = {
                        "max_drawdown_3m": risk_record.max_drawdown_3m,
                        "max_drawdown_6m": risk_record.max_drawdown_6m,
                        "max_drawdown_1y": risk_record.max_drawdown_1y,
                        "max_drawdown_3y": risk_record.max_drawdown_3y,
                        "max_drawdown_all": risk_record.max_drawdown_all,
                        "sharpe_ratio_1y": risk_record.sharpe_ratio_1y,
                        "sharpe_ratio_3y": risk_record.sharpe_ratio_3y,
                        "volatility_1y": risk_record.volatility_1y,
                        "volatility_3y": risk_record.volatility_3y,
                        "annual_return_1y": risk_record.annual_return_1y,
                        "annual_return_3y": risk_record.annual_return_3y,
                        "calmar_ratio_1y": risk_record.calmar_ratio_1y,
                        "calmar_ratio_3y": risk_record.calmar_ratio_3y,
                    }
                else:
                    # 风险指标缺失，从缓存的净值数据计算
                    net_worth_trend = data.get("net_worth_trend", [])
                    risk_metrics = calculate_risk_metrics(net_worth_trend)

                    if risk_metrics:
                        # 保存到 FundRiskMetrics
                        _save_risk_metrics(db, fund_code, risk_metrics)
                        db.commit()
                        data["risk_metrics"] = risk_metrics
                    else:
                        data["risk_metrics"] = {}

                data["data_source"] = "cache"
                data["cache_time"] = (
                    trend_record.updated_time.isoformat() if trend_record.updated_time else None
                )
                return data

        # 从API获取新数据
        api_data = gateway.fetch_detail(fund_code)
        if not api_data:
            # 如果API失败，尝试返回缓存数据
            if trend_record:
                data = _build_cached_response(db, fund_code)
                if data:
                    if risk_record and risk_record.sharpe_ratio_1y is not None:
                        data["risk_metrics"] = {
                            "max_drawdown_3m": risk_record.max_drawdown_3m,
                            "max_drawdown_6m": risk_record.max_drawdown_6m,
                            "max_drawdown_1y": risk_record.max_drawdown_1y,
                            "max_drawdown_3y": risk_record.max_drawdown_3y,
                            "max_drawdown_all": risk_record.max_drawdown_all,
                            "sharpe_ratio_1y": risk_record.sharpe_ratio_1y,
                            "sharpe_ratio_3y": risk_record.sharpe_ratio_3y,
                            "volatility_1y": risk_record.volatility_1y,
                            "volatility_3y": risk_record.volatility_3y,
                            "annual_return_1y": risk_record.annual_return_1y,
                            "annual_return_3y": risk_record.annual_return_3y,
                            "calmar_ratio_1y": risk_record.calmar_ratio_1y,
                            "calmar_ratio_3y": risk_record.calmar_ratio_3y,
                        }
                    else:
                        net_worth_trend = data.get("net_worth_trend", [])
                        risk_metrics = calculate_risk_metrics(net_worth_trend)
                        if risk_metrics:
                            _save_risk_metrics(db, fund_code, risk_metrics)
                            db.commit()
                        data["risk_metrics"] = risk_metrics or {}
                    data["data_source"] = "stale_cache"
                    return data
            raise ServiceError({"error": "Failed to fetch fund data"}, 500)

        # 计算风险指标
        net_worth_trend = api_data.get("net_worth_trend", [])
        risk_metrics = calculate_risk_metrics(net_worth_trend)

        # 保存到数据库（所有相关表）
        save_sections(db, fund_code, api_data)
        if risk_metrics:
            _save_risk_metrics(db, fund_code, risk_metrics)
        db.commit()

        # 返回数据
        api_data["risk_metrics"] = risk_metrics or {}
        api_data["data_source"] = "api"
        return api_data

    except ServiceError:
        raise
    except Exception as e:
        logger.warning(f"Error fetching fund compare data: {e}")
        db.rollback()
        raise ServiceError({"error": str(e)}, 500)
