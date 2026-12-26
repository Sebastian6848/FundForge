from datetime import datetime, timedelta

from fundforge.analytics.risk import calculate_risk_metrics
from fundforge.data.providers.data_bridge.client import get_data_service_client
from fundforge.funds.codes import _normalize_fund_code
from fundforge.funds.industry import _refresh_fund_industry_tag
from fundforge.funds.storage import _save_risk_metrics
from fundforge.infrastructure.database.models import FundBasicInfo, FundRiskMetrics


def _nav_history_to_risk_input(payload):
    data = payload.get('data', {}) if isinstance(payload, dict) else {}
    items = data.get('items', []) if isinstance(data, dict) else []
    trend = []
    for item in items:
        if not isinstance(item, dict):
            continue
        nav = item.get('nav')
        date = item.get('date')
        if nav is not None and date:
            trend.append({'date': str(date), 'net_worth': nav})
    return trend


def update_single_fund_risk_metrics(fund_code, db):
    fund_code = _normalize_fund_code(fund_code)
    try:
        payload = get_data_service_client().get_fund_nav_history(fund_code)
        net_worth_trend = _nav_history_to_risk_input(payload)
        if len(net_worth_trend) < 30:
            print(f"[补充风险] 跳过 {fund_code}: 净值不足({len(net_worth_trend)}条)", flush=True)
            return False
        risk_metrics = calculate_risk_metrics(net_worth_trend)
        if not risk_metrics:
            print(f"[补充风险] 跳过 {fund_code}: 风险计算失败(可能数据异常或基金太新)", flush=True)
            return False
        _save_risk_metrics(db, fund_code, risk_metrics)
        _refresh_fund_industry_tag(db, fund_code, fetch_holdings_if_missing=True)
        db.commit()
        return True
    except Exception as e:
        db.rollback()
        print(f"[补充风险] 异常 {fund_code}: {e}", flush=True)
        return False


def _select_nav_candidates(db):
    """选择需要更新风险指标的基金：缺失风险数据或数据过期（超过7天）。"""
    cutoff_date = datetime.now() - timedelta(days=7)

    basic_rows = db.query(FundBasicInfo.fund_code, FundBasicInfo.fund_name, FundBasicInfo.fund_type).all()

    risk_rows = db.query(
        FundRiskMetrics.fund_code, FundRiskMetrics.sharpe_ratio_1y, FundRiskMetrics.updated_time
    ).all()
    risk_map = {r.fund_code: (r.sharpe_ratio_1y, r.updated_time) for r in risk_rows}

    candidates = []
    for basic in basic_rows:
        code = basic.fund_code
        if code not in risk_map:
            # 无风险指标记录
            candidates.append(
                {
                    'code': code,
                    'name': basic.fund_name,
                    'type': basic.fund_type or '',
                }
            )
        else:
            sharpe, updated = risk_map[code]
            if sharpe is None:
                # 有记录但缺失关键指标（夏普为空）
                candidates.append(
                    {
                        'code': code,
                        'name': basic.fund_name,
                        'type': basic.fund_type or '',
                    }
                )
            elif updated is None or updated < cutoff_date:
                # 数据过期（超过7天未更新）
                candidates.append(
                    {
                        'code': code,
                        'name': basic.fund_name,
                        'type': basic.fund_type or '',
                    }
                )

    candidates.sort(key=lambda item: item['code'])
    print(f"[筛查更新] 风险指标候选: {len(candidates)}只 (缺风险或过期>7天)", flush=True)
    return candidates
