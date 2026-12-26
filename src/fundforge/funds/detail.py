from fundforge.analytics.risk import calculate_risk_metrics
from fundforge.core.errors import ServiceError
from fundforge.core.json import _json_dumps
from fundforge.data.gateway import fetch_detail
from fundforge.data.snapshots import save_snapshot
from fundforge.funds.codes import _normalize_fund_code
from fundforge.funds.industry import _sync_fund_industry_response
from fundforge.funds.storage import _build_cached_response, _save_risk_metrics
from fundforge.funds.valuation import _sync_latest_official_nav, _upsert_fund_estimate
from fundforge.infrastructure.database.models import FundBasicInfo, FundExtraData, FundPortfolio, FundTrend


def load_detail(db, fund_code: str, source: str = "") -> dict:
    code = _normalize_fund_code(fund_code)
    if not code:
        raise ServiceError({"error": "Fund code is required"}, 400)

    detail = fetch_detail(code, source)
    if not detail:
        detail = _build_cached_response(db, code)
        if not detail:
            raise ServiceError({"error": "Fund not found"}, 404)
        detail['_data_source'] = {'mode': 'cache', 'used': 'cache', 'fallback': True}
        detail['risk_metrics'] = calculate_risk_metrics(detail.get('net_worth_trend')) or {}
        tag_source = 'cached_response'
    elif detail['_data_source'].get('used') == 'legacy':
        _store_legacy_detail(db, code, detail)
        return save_snapshot(db, code, detail)
    else:
        tag_source = (
            'auto_data_service_detail' if detail['_data_source']['mode'] == 'auto' else 'data_service_detail'
        )

    detail = _sync_fund_industry_response(db, code, detail, source=tag_source)
    return save_snapshot(db, code, detail)


def _store_legacy_detail(db, fund_code, fund_data):
    basic_info = fund_data.get('basic_info', {})
    performance = fund_data.get('performance', {})
    trend = {
        'net_worth_trend': fund_data.get('net_worth_trend', []),
        'accumulated_net_worth': fund_data.get('accumulated_net_worth', []),
        'position_trend': fund_data.get('position_trend', []),
        'total_return_trend': fund_data.get('total_return_trend', []),
        'ranking_trend': fund_data.get('ranking_trend', []),
        'ranking_percentage': fund_data.get('ranking_percentage', []),
        'scale_fluctuation': fund_data.get('scale_fluctuation', {}),
    }
    estimate = fund_data.get('realtime_estimate', {})
    fund_data = _sync_fund_industry_response(db, fund_code, fund_data, source='fund_detail')
    portfolio = fund_data.get('portfolio', {})
    extra = {
        'holder_structure': fund_data.get('holder_structure', {}),
        'asset_allocation': fund_data.get('asset_allocation', {}),
        'performance_evaluation': fund_data.get('performance_evaluation', {}),
        'fund_managers': fund_data.get('fund_managers', []),
        'subscription_redemption': fund_data.get('subscription_redemption', {}),
        'same_type_funds': fund_data.get('same_type_funds', []),
    }

    basic_record = db.query(FundBasicInfo).filter(FundBasicInfo.fund_code == fund_code).first()
    if basic_record:
        basic_record.fund_name = basic_info.get('fund_name')
        basic_record.fund_type = basic_info.get('fund_type')
        basic_record.original_rate = basic_info.get('original_rate')
        basic_record.current_rate = basic_info.get('current_rate')
        basic_record.min_subscription_amount = basic_info.get('min_subscription_amount')
        basic_record.is_hb = basic_info.get('is_hb')
        basic_record.basic_json = _json_dumps(basic_info)
        basic_record.performance_json = _json_dumps(performance)
        # 设置可排序的收益率字段
        try:
            basic_record.return_1y = (
                float(performance.get('1_year_return')) if performance.get('1_year_return') else None
            )
        except (ValueError, TypeError):
            basic_record.return_1y = None
    else:
        # 解析收益率用于排序
        return_1y_val = None
        try:
            return_1y_val = (
                float(performance.get('1_year_return')) if performance.get('1_year_return') else None
            )
        except (ValueError, TypeError):
            pass
        basic_record = FundBasicInfo(
            fund_code=fund_code,
            fund_name=basic_info.get('fund_name') or fund_code,
            fund_type=basic_info.get('fund_type'),
            original_rate=basic_info.get('original_rate'),
            current_rate=basic_info.get('current_rate'),
            min_subscription_amount=basic_info.get('min_subscription_amount'),
            is_hb=basic_info.get('is_hb'),
            return_1y=return_1y_val,
            basic_json=_json_dumps(basic_info),
            performance_json=_json_dumps(performance),
        )
        db.add(basic_record)

    trend_record = db.query(FundTrend).filter(FundTrend.fund_code == fund_code).first()
    # Only overwrite cached net_worth_trend if fresh data is non-empty
    # Prevents API glitches from wiping valid cached data
    fresh_nwt = trend['net_worth_trend']
    fresh_acw = trend['accumulated_net_worth']
    fresh_pos = trend['position_trend']
    fresh_total_ret = trend['total_return_trend']
    fresh_rank = trend['ranking_trend']
    fresh_rank_pct = trend['ranking_percentage']
    fresh_scale = trend['scale_fluctuation']

    if trend_record:
        if fresh_nwt:
            trend_record.net_worth_trend_json = _json_dumps(fresh_nwt)
        if fresh_acw:
            trend_record.accumulated_net_worth_json = _json_dumps(fresh_acw)
        if fresh_pos:
            trend_record.position_trend_json = _json_dumps(fresh_pos)
        if fresh_total_ret:
            trend_record.total_return_trend_json = _json_dumps(fresh_total_ret)
        if fresh_rank:
            trend_record.ranking_trend_json = _json_dumps(fresh_rank)
        if fresh_rank_pct:
            trend_record.ranking_percentage_json = _json_dumps(fresh_rank_pct)
        if fresh_scale:
            trend_record.scale_fluctuation_json = _json_dumps(fresh_scale)
    else:
        trend_record = FundTrend(
            fund_code=fund_code,
            net_worth_trend_json=_json_dumps(fresh_nwt),
            accumulated_net_worth_json=_json_dumps(fresh_acw),
            position_trend_json=_json_dumps(fresh_pos),
            total_return_trend_json=_json_dumps(fresh_total_ret),
            ranking_trend_json=_json_dumps(fresh_rank),
            ranking_percentage_json=_json_dumps(fresh_rank_pct),
            scale_fluctuation_json=_json_dumps(fresh_scale),
        )
        db.add(trend_record)

    estimate_result = _upsert_fund_estimate(
        db,
        fund_code,
        name=estimate.get('name'),
        net_worth=estimate.get('net_worth'),
        net_worth_date=estimate.get('net_worth_date'),
        estimate_value=estimate.get('estimate_value'),
        estimate_change=estimate.get('estimate_change'),
        estimate_time=estimate.get('estimate_time'),
    )
    estimate_result = _sync_latest_official_nav(db, fund_code, estimate_result)
    if isinstance(estimate_result, dict):
        fund_data['realtime_estimate'] = {
            **estimate,
            'net_worth': estimate_result.get('net_worth'),
            'net_worth_date': estimate_result.get('net_worth_date'),
            'estimate_value': estimate_result.get('estimate_value'),
            'estimate_change': estimate_result.get('estimate_change'),
            'estimate_time': estimate_result.get('estimate_time'),
        }

    portfolio_record = db.query(FundPortfolio).filter(FundPortfolio.fund_code == fund_code).first()
    if portfolio_record:
        portfolio_record.stock_codes_json = _json_dumps(portfolio.get('stock_codes', []))
        portfolio_record.bond_codes_json = _json_dumps(portfolio.get('bond_codes', []))
        portfolio_record.stock_codes_new_json = _json_dumps(portfolio.get('stock_codes_new', []))
        portfolio_record.bond_codes_new_json = _json_dumps(portfolio.get('bond_codes_new', []))
    else:
        portfolio_record = FundPortfolio(
            fund_code=fund_code,
            stock_codes_json=_json_dumps(portfolio.get('stock_codes', [])),
            bond_codes_json=_json_dumps(portfolio.get('bond_codes', [])),
            stock_codes_new_json=_json_dumps(portfolio.get('stock_codes_new', [])),
            bond_codes_new_json=_json_dumps(portfolio.get('bond_codes_new', [])),
        )
        db.add(portfolio_record)

    extra_record = db.query(FundExtraData).filter(FundExtraData.fund_code == fund_code).first()
    if extra_record:
        extra_record.holder_structure_json = _json_dumps(extra['holder_structure'])
        extra_record.asset_allocation_json = _json_dumps(extra['asset_allocation'])
        extra_record.performance_evaluation_json = _json_dumps(extra['performance_evaluation'])
        extra_record.fund_managers_json = _json_dumps(extra['fund_managers'])
        extra_record.subscription_redemption_json = _json_dumps(extra['subscription_redemption'])
        extra_record.same_type_funds_json = _json_dumps(extra['same_type_funds'])
    else:
        extra_record = FundExtraData(
            fund_code=fund_code,
            holder_structure_json=_json_dumps(extra['holder_structure']),
            asset_allocation_json=_json_dumps(extra['asset_allocation']),
            performance_evaluation_json=_json_dumps(extra['performance_evaluation']),
            fund_managers_json=_json_dumps(extra['fund_managers']),
            subscription_redemption_json=_json_dumps(extra['subscription_redemption']),
            same_type_funds_json=_json_dumps(extra['same_type_funds']),
        )
        db.add(extra_record)

    # 【数据一致性】同时更新风险指标，确保详情/对比/筛选数据统一
    net_worth_trend = fund_data.get('net_worth_trend', [])
    if net_worth_trend and len(net_worth_trend) >= 30:
        risk_metrics = calculate_risk_metrics(net_worth_trend)
        if risk_metrics:
            _save_risk_metrics(db, fund_code, risk_metrics)
            # 将风险指标也附加到返回数据中
            fund_data['risk_metrics'] = risk_metrics
