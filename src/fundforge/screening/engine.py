import math

from sqlalchemy import Float, asc, cast, desc, func, or_

from fundforge.core.json import _json_loads
from fundforge.infrastructure.database.models import (
    FundBasicInfo,
    FundIndustryTag,
    FundRiskMetrics,
    FundScreeningRank,
)


def screen(db, data):
    """
    高级基金筛选查询（使用 JOIN 关联查询）
    数据来源：FundBasicInfo + FundRiskMetrics + FundScreeningRank
    """

    # 筛选条件
    filters = data.get('filters', {})

    # 排序
    sort_by = data.get('sort_by', 'sharpe_ratio_1y')
    sort_order = data.get('sort_order', 'desc')

    # 分页
    page = data.get('page', 1)
    page_size = data.get('page_size', 20)

    # 预设策略
    strategy = data.get('strategy')

    # 基础查询：JOIN 三个表
    query = (
        db.query(FundBasicInfo, FundRiskMetrics, FundScreeningRank, FundIndustryTag)
        .outerjoin(FundRiskMetrics, FundBasicInfo.fund_code == FundRiskMetrics.fund_code)
        .outerjoin(FundScreeningRank, FundBasicInfo.fund_code == FundScreeningRank.fund_code)
        .outerjoin(FundIndustryTag, FundBasicInfo.fund_code == FundIndustryTag.fund_code)
    )

    # 应用预设策略
    if strategy == '4433':
        query = query.filter(FundScreeningRank.pass_4433 == 1)

    elif strategy == 'high_sharpe':
        query = query.filter(FundRiskMetrics.sharpe_ratio_1y > 2, FundRiskMetrics.volatility_1y < 25)

    elif strategy == 'low_volatility':
        query = query.filter(FundRiskMetrics.volatility_1y < 15, FundRiskMetrics.max_drawdown_1y < 15)

    elif strategy == 'anti_fragile':
        query = query.filter(FundRiskMetrics.max_drawdown_1y < 20, FundRiskMetrics.annual_return_1y > 0)

    # 应用自定义筛选条件
    if filters.get('fund_types'):
        type_conditions = []
        for t in filters['fund_types']:
            type_conditions.append(FundBasicInfo.fund_type.like(f'%{t}%'))
        if type_conditions:
            query = query.filter(or_(*type_conditions))

    # 关键词搜索（基金代码/名称）
    if filters.get('keyword'):
        kw = f'%{filters["keyword"]}%'
        query = query.filter(or_(FundBasicInfo.fund_code.like(kw), FundBasicInfo.fund_name.like(kw)))

    # 近1年收益率范围
    if filters.get('return_1y_min') is not None:
        query = query.filter(FundBasicInfo.return_1y >= filters['return_1y_min'])
    if filters.get('return_1y_max') is not None:
        query = query.filter(FundBasicInfo.return_1y <= filters['return_1y_max'])

    extra_return_filter_map = {
        'return_1m': cast(func.json_extract(FundBasicInfo.performance_json, '$.1_month_return'), Float),
        'return_3m': cast(func.json_extract(FundBasicInfo.performance_json, '$.3_month_return'), Float),
        'return_6m': cast(func.json_extract(FundBasicInfo.performance_json, '$.6_month_return'), Float),
        'return_3y': cast(func.json_extract(FundBasicInfo.performance_json, '$.3_year_return'), Float),
    }
    for key, column in extra_return_filter_map.items():
        if filters.get(f'{key}_min') is not None:
            query = query.filter(column >= filters[f'{key}_min'])
        if filters.get(f'{key}_max') is not None:
            query = query.filter(column <= filters[f'{key}_max'])

    # 快速类型筛选（精确匹配）
    if filters.get('quick_fund_type'):
        query = query.filter(FundBasicInfo.fund_type == filters['quick_fund_type'])

    # 风险指标筛选
    if filters.get('sharpe_min') is not None:
        query = query.filter(FundRiskMetrics.sharpe_ratio_1y >= filters['sharpe_min'])

    if filters.get('volatility_max') is not None:
        query = query.filter(FundRiskMetrics.volatility_1y <= filters['volatility_max'])

    if filters.get('max_drawdown_max') is not None:
        query = query.filter(FundRiskMetrics.max_drawdown_1y <= filters['max_drawdown_max'])

    if filters.get('calmar_min') is not None:
        query = query.filter(FundRiskMetrics.calmar_ratio_1y >= filters['calmar_min'])

    risk_max_filter_map = {
        'max_drawdown_3m': FundRiskMetrics.max_drawdown_3m,
        'max_drawdown_6m': FundRiskMetrics.max_drawdown_6m,
        'max_drawdown_1y': FundRiskMetrics.max_drawdown_1y,
        'max_drawdown_3y': FundRiskMetrics.max_drawdown_3y,
        'max_drawdown_all': FundRiskMetrics.max_drawdown_all,
        'volatility_1y': FundRiskMetrics.volatility_1y,
        'volatility_3y': FundRiskMetrics.volatility_3y,
    }
    risk_min_filter_map = {
        'sharpe_ratio_1y': FundRiskMetrics.sharpe_ratio_1y,
        'sharpe_ratio_3y': FundRiskMetrics.sharpe_ratio_3y,
        'calmar_ratio_1y': FundRiskMetrics.calmar_ratio_1y,
        'calmar_ratio_3y': FundRiskMetrics.calmar_ratio_3y,
    }
    risk_range_filter_map = {
        'annual_return_1y': FundRiskMetrics.annual_return_1y,
        'annual_return_3y': FundRiskMetrics.annual_return_3y,
    }
    for key, column in risk_max_filter_map.items():
        if filters.get(f'{key}_max') is not None:
            query = query.filter(column <= filters[f'{key}_max'])
    for key, column in risk_min_filter_map.items():
        if filters.get(f'{key}_min') is not None:
            query = query.filter(column >= filters[f'{key}_min'])
    for key, column in risk_range_filter_map.items():
        if filters.get(f'{key}_min') is not None:
            query = query.filter(column >= filters[f'{key}_min'])
        if filters.get(f'{key}_max') is not None:
            query = query.filter(column <= filters[f'{key}_max'])

    # 排名筛选
    if filters.get('rank_1y_max') is not None:
        query = query.filter(FundScreeningRank.rank_pct_1y <= filters['rank_1y_max'])
    if filters.get('rank_3m_max') is not None:
        query = query.filter(FundScreeningRank.rank_pct_3m <= filters['rank_3m_max'])

    rank_filter_map = {
        'rank_pct_1m': FundScreeningRank.rank_pct_1m,
        'rank_pct_3m': FundScreeningRank.rank_pct_3m,
        'rank_pct_6m': FundScreeningRank.rank_pct_6m,
        'rank_pct_1y': FundScreeningRank.rank_pct_1y,
        'rank_pct_2y': FundScreeningRank.rank_pct_2y,
        'rank_pct_3y': FundScreeningRank.rank_pct_3y,
    }
    for key, column in rank_filter_map.items():
        if filters.get(f'{key}_max') is not None:
            query = query.filter(column <= filters[f'{key}_max'])
    if filters.get('pass_4433') is True:
        query = query.filter(FundScreeningRank.pass_4433 == 1)

    # 排序（根据排序字段选择对应的表）
    sort_map = {
        'sharpe_ratio_1y': FundRiskMetrics.sharpe_ratio_1y,
        'sharpe_ratio_3y': FundRiskMetrics.sharpe_ratio_3y,
        'return_1m': cast(func.json_extract(FundBasicInfo.performance_json, '$.1_month_return'), Float),
        'return_3m': cast(func.json_extract(FundBasicInfo.performance_json, '$.3_month_return'), Float),
        'return_6m': cast(func.json_extract(FundBasicInfo.performance_json, '$.6_month_return'), Float),
        'return_1y': FundBasicInfo.return_1y,
        'return_3y': cast(func.json_extract(FundBasicInfo.performance_json, '$.3_year_return'), Float),
        'volatility_1y': FundRiskMetrics.volatility_1y,
        'volatility_3y': FundRiskMetrics.volatility_3y,
        'max_drawdown_1y': FundRiskMetrics.max_drawdown_1y,
        'max_drawdown_3m': FundRiskMetrics.max_drawdown_3m,
        'max_drawdown_6m': FundRiskMetrics.max_drawdown_6m,
        'max_drawdown_3y': FundRiskMetrics.max_drawdown_3y,
        'max_drawdown_all': FundRiskMetrics.max_drawdown_all,
        'calmar_ratio_1y': FundRiskMetrics.calmar_ratio_1y,
        'calmar_ratio_3y': FundRiskMetrics.calmar_ratio_3y,
        'annual_return_1y': FundRiskMetrics.annual_return_1y,
        'annual_return_3y': FundRiskMetrics.annual_return_3y,
        'rank_pct_1y': FundScreeningRank.rank_pct_1y,
        'rank_pct_1m': FundScreeningRank.rank_pct_1m,
        'rank_pct_3m': FundScreeningRank.rank_pct_3m,
        'rank_pct_6m': FundScreeningRank.rank_pct_6m,
        'rank_pct_2y': FundScreeningRank.rank_pct_2y,
        'rank_pct_3y': FundScreeningRank.rank_pct_3y,
        'fund_code': FundBasicInfo.fund_code,
        'fund_name': FundBasicInfo.fund_name,
        'fund_type': FundBasicInfo.fund_type,
        'industry_tag_name': FundIndustryTag.industry_tag,
        'updated_time': FundBasicInfo.updated_time,
    }

    sort_column = sort_map.get(sort_by, FundRiskMetrics.sharpe_ratio_1y)
    if sort_order == 'desc':
        query = query.order_by(desc(sort_column))
    else:
        query = query.order_by(asc(sort_column))

    # 计算总数
    industry_filters = [
        str(item).strip() for item in (filters.get('industry_tags') or []) if str(item).strip()
    ]

    if industry_filters:
        query = query.filter(FundIndustryTag.industry_tag.in_(industry_filters))

    total_count = query.count()
    offset = (page - 1) * page_size
    results = query.offset(offset).limit(page_size).all()

    # 构建返回数据
    fund_list = []

    # 脏数据自动清理标记（不立即清理，而是返回NULL，防止展示离谱数据）
    # 如果用户需要修复，可以点击“更新数据”
    for basic, risk, rank, industry_tag in results:
        # 解析业绩数据
        perf = _json_loads(basic.performance_json, {}) if basic else {}

        # 脏数据检测：如果波动率 > 1000%，视为无效数据
        is_dirty_risk = risk and risk.volatility_1y and risk.volatility_1y > 1000

        fund_list.append(
            {
                'fund_code': basic.fund_code if basic else None,
                'fund_name': basic.fund_name if basic else None,
                'fund_type': basic.fund_type if basic else None,
                # 业绩数据（来自 FundBasicInfo.performance_json）
                'return_1m': perf.get('1_month_return'),
                'return_3m': perf.get('3_month_return'),
                'return_6m': perf.get('6_month_return'),
                # 如果近1年收益率为 "0.00" 且实际上可能是空数据，则转为 None 或 "--"
                'return_1y': perf.get('1_year_return')
                if perf.get('1_year_return') not in ['0.00', 0.0, 0, '']
                else None,
                'return_3y': perf.get('3_year_return')
                if perf.get('3_year_return') not in ['0.00', 0.0, 0, '']
                else None,
                # 风险指标（来自 FundRiskMetrics），如果脏数据则隐藏
                'max_drawdown_3m': (risk.max_drawdown_3m if risk else None) if not is_dirty_risk else None,
                'max_drawdown_6m': (risk.max_drawdown_6m if risk else None) if not is_dirty_risk else None,
                'max_drawdown_1y': (risk.max_drawdown_1y if risk else None) if not is_dirty_risk else None,
                'max_drawdown_3y': (risk.max_drawdown_3y if risk else None) if not is_dirty_risk else None,
                'max_drawdown_all': (risk.max_drawdown_all if risk else None) if not is_dirty_risk else None,
                'volatility_1y': (risk.volatility_1y if risk else None) if not is_dirty_risk else None,
                'volatility_3y': (risk.volatility_3y if risk else None) if not is_dirty_risk else None,
                'sharpe_ratio_1y': (risk.sharpe_ratio_1y if risk else None) if not is_dirty_risk else None,
                'sharpe_ratio_3y': (risk.sharpe_ratio_3y if risk else None) if not is_dirty_risk else None,
                'calmar_ratio_1y': (risk.calmar_ratio_1y if risk else None) if not is_dirty_risk else None,
                'calmar_ratio_3y': (risk.calmar_ratio_3y if risk else None) if not is_dirty_risk else None,
                'annual_return_1y': (risk.annual_return_1y if risk else None) if not is_dirty_risk else None,
                'annual_return_3y': (risk.annual_return_3y if risk else None) if not is_dirty_risk else None,
                # 排名数据（来自 FundScreeningRank）
                'rank_pct_1m': rank.rank_pct_1m if rank else None,
                'rank_pct_3m': rank.rank_pct_3m if rank else None,
                'rank_pct_6m': rank.rank_pct_6m if rank else None,
                'rank_pct_1y': rank.rank_pct_1y if rank else None,
                'rank_pct_2y': rank.rank_pct_2y if rank else None,
                'rank_pct_3y': rank.rank_pct_3y if rank else None,
                'pass_4433': (rank.pass_4433 == 1) if rank else False,
                'industry_tag': (
                    {
                        'name': industry_tag.industry_tag,
                        'ratio': industry_tag.industry_ratio,
                        'count': industry_tag.industry_count,
                        'basis': industry_tag.basis,
                        'source': industry_tag.source,
                    }
                    if industry_tag
                    else None
                ),
                'industry_tag_name': industry_tag.industry_tag if industry_tag else None,
                # 时间戳
                'updated_time': basic.updated_time.isoformat() if basic and basic.updated_time else None,
            }
        )

    return {
        'total': total_count,
        'page': page,
        'page_size': page_size,
        'total_pages': math.ceil(total_count / page_size) if total_count > 0 else 0,
        'data': fund_list,
    }
