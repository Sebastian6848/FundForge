from sqlalchemy import desc, func, or_

from fundforge.core.errors import ServiceError
from fundforge.core.json import _json_loads
from fundforge.data.pipelines.industry import (
    _collect_stock_codes_from_portfolios,
    batch_refresh_fund_industry_tags,
    build_stock_industry_dictionary_from_akshare,
    warm_stock_industry_dictionary,
)
from fundforge.data.pipelines.nav import update_single_fund_risk_metrics
from fundforge.funds.codes import _normalize_fund_code
from fundforge.funds.industry import _screening_industry_context
from fundforge.infrastructure.database.models import (
    FundBasicInfo,
    FundExtraData,
    FundIndustryTag,
    FundPortfolio,
    FundRiskMetrics,
    FundScreeningRank,
    StockIndustry,
)
from fundforge.market.industry import rebuild_industry_performance_stats
from fundforge.screening.sectors import SHENWAN_SECTOR_MAP


def get_available_fund_types(db, data):
    """获取符合当前筛选条件的所有基金类型（用于快速筛选）"""
    strategy = data.get('strategy')
    filters = data.get('filters', {})

    # 基础查询
    query = db.query(FundBasicInfo.fund_type).distinct()

    # 关联排名表（用于4433筛选）
    if strategy == '4433':
        query = query.join(FundScreeningRank, FundBasicInfo.fund_code == FundScreeningRank.fund_code).filter(
            FundScreeningRank.pass_4433 == 1
        )

    # 关联风险指标表（用于其他策略）
    if strategy in ['high_sharpe', 'low_volatility', 'anti_fragile']:
        query = query.join(FundRiskMetrics, FundBasicInfo.fund_code == FundRiskMetrics.fund_code)

        if strategy == 'high_sharpe':
            query = query.filter(FundRiskMetrics.sharpe_ratio_1y > 2, FundRiskMetrics.volatility_1y < 25)
        elif strategy == 'low_volatility':
            query = query.filter(FundRiskMetrics.volatility_1y < 15, FundRiskMetrics.max_drawdown_1y < 15)
        elif strategy == 'anti_fragile':
            query = query.filter(FundRiskMetrics.max_drawdown_1y < 20, FundRiskMetrics.annual_return_1y > 0)

    # 应用自定义类型筛选
    if filters.get('fund_types'):
        type_conditions = []
        for t in filters['fund_types']:
            type_conditions.append(FundBasicInfo.fund_type.like(f'%{t}%'))
        if type_conditions:
            query = query.filter(or_(*type_conditions))

    # 获取所有符合条件的类型
    result = query.filter(FundBasicInfo.fund_type != None).all()
    types = sorted([r[0] for r in result if r[0]])

    return {'types': types}


def get_screening_industry_tags(db):
    """Return available fund industry tags grouped by Shenwan sector hierarchy."""
    if db.query(FundIndustryTag).count() == 0:
        fund_codes = [row[0] for row in db.query(FundPortfolio.fund_code).all() if row[0]]
        _screening_industry_context(db, fund_codes)
        rebuild_industry_performance_stats(db)
        try:
            db.commit()
        except Exception:
            db.rollback()

    stats = {}
    rows = (
        db.query(FundIndustryTag.industry_tag, func.count(FundIndustryTag.fund_code))
        .group_by(FundIndustryTag.industry_tag)
        .all()
    )
    for name, count in rows:
        name = name or '混合型'
        item = stats.setdefault(
            name,
            {
                'name': name,
                'count': 0,
            },
        )
        item['count'] += count or 0

    items = sorted(stats.values(), key=lambda item: item['count'], reverse=True)

    # 非申万标签的额外分组（市场区域、基金大类、策略概念）
    FUND_TYPE_GROUPS = {'固收类', '宽基指数', '策略概念'}
    NON_SHENWAN_GROUPS = {
        '全球市场': [
            '港股',
            '美股',
            '全球市场',
            '印度市场',
            '越南市场',
            '日本市场',
            '德国市场',
            '法国市场',
            '英国市场',
            '韩国市场',
            '东南亚市场',
            '新兴市场',
            '港股科技',
            '美股科技',
            '海外',
        ],
        '固收类': ['债券型', '货币型', '纯债', '可转债'],
        '策略概念': ['红利', '量化', '灵活配置', '行业轮动', '价值', '成长'],
        '宽基指数': [
            '沪深300',
            '中证500',
            '上证50',
            '创业板指',
            '科创50',
            '中证1000',
            '中证2000',
            '宽基',
            '指数',
            '指数基金',
            '指数联接',
        ],
    }

    groups = {}
    ungrouped = []
    for item in items:
        name = item['name']
        sector = SHENWAN_SECTOR_MAP.get(name)
        if not sector:
            for group_name, tag_list in NON_SHENWAN_GROUPS.items():
                if name in tag_list:
                    sector = group_name
                    break
        if sector:
            g = groups.setdefault(sector, {'name': sector, 'tags': [], 'count': 0})
            g['tags'].append(item)
            g['count'] += item['count']
        else:
            ungrouped.append(item)

    result_groups = sorted(groups.values(), key=lambda g: -g['count'])
    for g in result_groups:
        g['tags'] = sorted(g['tags'], key=lambda t: -t['count'])

    # 分为两大类：基金大类 vs 行业/市场板块
    fund_type_groups = []
    sector_groups = []
    for g in result_groups:
        if g['name'] in FUND_TYPE_GROUPS:
            fund_type_groups.append(g)
        else:
            sector_groups.append(g)

    return {
        'fundTypeGroups': fund_type_groups,
        'sectorGroups': sector_groups,
        'ungrouped': sorted(ungrouped, key=lambda t: -t['count']),
    }


def rebuild_screening_industry_tags(db, data):
    """Rebuild persisted fund industry tags from cached holdings and stock industries."""
    force = bool(data.get('force', True))
    limit = data.get('limit')
    fund_codes = [row[0] for row in db.query(FundBasicInfo.fund_code).all() if row[0]]
    try:
        result = batch_refresh_fund_industry_tags(
            db,
            fund_codes=fund_codes,
            force=force,
            limit=limit,
            build_full_dictionary=True,
            allow_missing_stock_network=True,
        )
        rebuild_industry_performance_stats(db)
    except Exception as exc:
        db.rollback()
        raise ServiceError({'success': False, 'error': str(exc)}, 500)
    db.commit()

    return {
        'success': True,
        'total': len(fund_codes),
        'processed': result,
    }


def get_stock_industry_status(db):
    total = db.query(StockIndustry).count()
    with_industry = (
        db.query(StockIndustry)
        .filter(
            StockIndustry.industry.isnot(None),
            StockIndustry.industry != '',
        )
        .count()
    )
    portfolio_stock_total = len(_collect_stock_codes_from_portfolios(db))
    latest = db.query(StockIndustry).order_by(desc(StockIndustry.updated_time)).first()
    return {
        'total': total,
        'with_industry': with_industry,
        'missing_industry': max(total - with_industry, 0),
        'portfolio_stock_total': portfolio_stock_total,
        'portfolio_stock_unmapped': max(portfolio_stock_total - with_industry, 0),
        'latest_update': latest.updated_time.isoformat() if latest and latest.updated_time else None,
    }


def warmup_stock_industry(db, data):
    force = bool(data.get('force'))
    limit = data.get('limit')
    fund_codes = data.get('fund_codes')
    if isinstance(fund_codes, str):
        fund_codes = [code.strip() for code in fund_codes.split(',') if code.strip()]
    try:
        result = warm_stock_industry_dictionary(
            db,
            fund_codes=fund_codes if isinstance(fund_codes, list) else None,
            force=force,
            limit=limit,
        )
        db.commit()
    except Exception as exc:
        db.rollback()
        raise ServiceError({'success': False, 'error': str(exc)}, 500)
    return {
        'success': True,
        'data': result,
    }


def build_stock_industry_from_akshare(db, data):
    try:
        result = build_stock_industry_dictionary_from_akshare(
            db,
            force=bool(data.get('force')),
            board_limit=data.get('board_limit'),
            stock_limit=data.get('stock_limit'),
        )
    except Exception as exc:
        db.rollback()
        raise ServiceError({'success': False, 'error': str(exc)}, 500)
    return {
        'success': True,
        'data': result,
    }


def get_screening_strategies():
    """获取预设筛选策略列表"""
    strategies = [
        {
            'id': '4433',
            'name': '4433法则',
            'description': '同类型基金中：近1/2/3年排名前25%，近3/6个月排名前33%',
            'tags': ['经典策略', '同类排名', '业绩稳定'],
        },
        {
            'id': 'high_sharpe',
            'name': '高夏普比率',
            'description': '夏普比率 > 2，单位风险收益最优',
            'tags': ['风险调整', '收益优化'],
        },
        {
            'id': 'low_volatility',
            'name': '低波动策略',
            'description': '波动率 < 15%，最大回撤 < 15%，稳健型',
            'tags': ['低风险', '稳健'],
        },
        {
            'id': 'anti_fragile',
            'name': '反脆弱策略',
            'description': '在极端行情中表现稳健的基金',
            'tags': ['抗跌', '极端行情'],
        },
        {
            'id': 'high_calmar',
            'name': '高卡玛比率',
            'description': '年化收益/最大回撤比值高，性价比最优',
            'tags': ['风险调整', '性价比'],
        },
    ]
    return {'strategies': strategies}


def get_screening_fund_detail(db, fund_code):
    fund_code = _normalize_fund_code(fund_code)
    """获取单只基金的筛选详情数据（JOIN 查询）"""

    # JOIN 查询
    result = (
        db.query(FundBasicInfo, FundRiskMetrics, FundScreeningRank, FundExtraData)
        .outerjoin(FundRiskMetrics, FundBasicInfo.fund_code == FundRiskMetrics.fund_code)
        .outerjoin(FundScreeningRank, FundBasicInfo.fund_code == FundScreeningRank.fund_code)
        .outerjoin(FundExtraData, FundBasicInfo.fund_code == FundExtraData.fund_code)
        .filter(FundBasicInfo.fund_code == fund_code)
        .first()
    )

    if not result:
        raise ServiceError({'error': 'Fund not found'}, 404)

    basic, risk, rank, extra = result
    perf = _json_loads(basic.performance_json, {})

    return {
        'fund_code': basic.fund_code,
        'fund_name': basic.fund_name,
        'fund_type': basic.fund_type,
        'returns': {
            '1m': perf.get('1_month_return'),
            '3m': perf.get('3_month_return'),
            '6m': perf.get('6_month_return'),
            '1y': perf.get('1_year_return'),
            '2y': perf.get('2_year_return'),
            '3y': perf.get('3_year_return'),
        },
        'risk_metrics': {
            'max_drawdown_1y': risk.max_drawdown_1y if risk else None,
            'max_drawdown_3y': risk.max_drawdown_3y if risk else None,
            'volatility_1y': risk.volatility_1y if risk else None,
            'volatility_3y': risk.volatility_3y if risk else None,
            'sharpe_ratio_1y': risk.sharpe_ratio_1y if risk else None,
            'sharpe_ratio_3y': risk.sharpe_ratio_3y if risk else None,
            'calmar_ratio_1y': risk.calmar_ratio_1y if risk else None,
            'calmar_ratio_3y': risk.calmar_ratio_3y if risk else None,
        },
        'rankings': {
            '1m': rank.rank_pct_1m if rank else None,
            '3m': rank.rank_pct_3m if rank else None,
            '6m': rank.rank_pct_6m if rank else None,
            '1y': rank.rank_pct_1y if rank else None,
            '2y': rank.rank_pct_2y if rank else None,
            '3y': rank.rank_pct_3y if rank else None,
        },
        'pass_4433': (rank.pass_4433 == 1) if rank else False,
        'updated_time': basic.updated_time.isoformat() if basic.updated_time else None,
    }


def update_single_fund(db, fund_code):
    fund_code = _normalize_fund_code(fund_code)
    """更新单只基金数据"""

    success = update_single_fund_risk_metrics(fund_code, db)

    if success:
        return {'message': f'Fund {fund_code} updated successfully'}
    else:
        raise ServiceError({'error': f'Failed to update fund {fund_code}'}, 500)
