import json
import logging

from fundforge.core.errors import ServiceError
from fundforge.core.fund_codes import normalize_fund_code
from fundforge.data.gateway import gateway
from fundforge.data.pipelines.valuation import (
    _estimate_is_after_nav,
    _normalize_date,
    _trend_daily_return,
    _upsert_fund_estimate,
    _value_to_string,
)
from fundforge.infrastructure.database.models import (
    FundEstimate,
    FundTrend,
    FundWatchlist,
    FundWatchlistGroup,
)
from fundforge.infrastructure.database.session import SessionLocal

logger = logging.getLogger(__name__)


def get_watchlist(db):
    """获取自选基金列表（按分组和排序顺序）"""

    # 获取所有分组
    groups = db.query(FundWatchlistGroup).order_by(FundWatchlistGroup.sort_order).all()

    # 获取所有基金
    watchlist = (
        db.query(FundWatchlist, FundEstimate, FundTrend.net_worth_trend_json)
        .outerjoin(FundEstimate, FundEstimate.fund_code == FundWatchlist.fund_code)
        .outerjoin(FundTrend, FundTrend.fund_code == FundWatchlist.fund_code)
        .order_by(FundWatchlist.sort_order)
        .all()
    )

    # 构建分组数据
    groups_data = []
    for group in groups:
        groups_data.append({'id': group.id, 'name': group.name, 'sort_order': group.sort_order})

    # 构建基金数据
    funds_data = []
    for item, estimate, trend_json in watchlist:

        net_worth = estimate.net_worth if estimate else None
        net_worth_date = estimate.net_worth_date if estimate else None
        display_change = estimate.estimate_change if estimate else None

        # 兜底：FundTrend 存储 pingzhongdata 的净值走势 JSON，
        # 解析取最新净值，如果比 FundEstimate (fundgz) 更新就覆盖
        try:
            if trend_json:
                trend_data = json.loads(trend_json)
                if isinstance(trend_data, list) and trend_data:
                    last = trend_data[-1]
                    if isinstance(last, dict):
                        t_nw = last.get('net_worth')
                        t_date = last.get('date')
                        if t_nw is not None and t_date is not None:
                            trend_change = _trend_daily_return(trend_data)
                            if not net_worth_date or _normalize_date(t_date) >= _normalize_date(
                                net_worth_date
                            ):
                                net_worth = str(t_nw)
                                net_worth_date = str(t_date)
                                if trend_change is not None and not _estimate_is_after_nav(
                                    estimate.estimate_time if estimate else None, t_date
                                ):
                                    display_change = _value_to_string(trend_change)
        except Exception:
            pass

        fund_data = {
            'fund_code': item.fund_code,
            'fund_name': item.fund_name,
            'fund_type': item.fund_type,
            'group_id': item.group_id,
            'sort_order': item.sort_order,
            'created_time': item.created_time.isoformat() if item.created_time else None,
            'net_worth': net_worth,
            'net_worth_date': net_worth_date,
            'estimate_value': estimate.estimate_value if estimate else None,
            'estimate_change': display_change,
            'estimate_time': estimate.estimate_time if estimate else None,
        }
        funds_data.append(fund_data)

    return {'groups': groups_data, 'data': funds_data}


def check_watchlist(db, fund_code):
    fund_code = normalize_fund_code(fund_code)
    """检查基金是否在自选列表中"""
    exists = db.query(FundWatchlist).filter(FundWatchlist.fund_code == fund_code).first() is not None
    return {'in_watchlist': exists}


def add_to_watchlist(db, data, *, session_factory=None):
    """添加基金到自选列表"""
    fund_code = normalize_fund_code(data.get('fund_code'))
    fund_name = data.get('fund_name', '')
    fund_type = data.get('fund_type', '')
    group_id = data.get('group_id')  # 可选的分组ID
    estimate_payload = data.get('estimate') if isinstance(data.get('estimate'), dict) else None

    if not fund_code:
        raise ServiceError({'error': 'Fund code is required'}, 400)

    # 检查是否已存在
    existing = db.query(FundWatchlist).filter(FundWatchlist.fund_code == fund_code).first()
    if existing:
        raise ServiceError({'error': 'Fund already in watchlist', 'fund_code': fund_code}, 409)

    # 获取当前最大排序值（在同一分组内）
    query = db.query(FundWatchlist)
    if group_id:
        query = query.filter(FundWatchlist.group_id == group_id)
    max_order = query.order_by(FundWatchlist.sort_order.desc()).first()
    new_order = (max_order.sort_order + 1) if max_order else 0

    # 创建新记录
    new_item = FundWatchlist(
        fund_code=fund_code, fund_name=fund_name, fund_type=fund_type, group_id=group_id, sort_order=new_order
    )

    try:
        db.add(new_item)
        estimate_result = None
        if estimate_payload:
            estimate_result = _upsert_fund_estimate(
                db,
                fund_code,
                name=estimate_payload.get('name') or fund_name,
                net_worth=_value_to_string(estimate_payload.get('net_worth')),
                net_worth_date=estimate_payload.get('net_worth_date'),
                estimate_value=_value_to_string(estimate_payload.get('estimate_value')),
                estimate_change=_value_to_string(estimate_payload.get('estimate_change')),
                estimate_time=estimate_payload.get('estimate_time'),
            )
        db.commit()
        if not estimate_result:
            try:
                estimate_db = (session_factory or SessionLocal)()
                try:
                    estimate_result = gateway.refresh_estimate(estimate_db, fund_code)
                    estimate_db.commit()
                finally:
                    estimate_db.close()
            except Exception as estimate_exc:
                logger.warning(f"add watchlist: initial estimate refresh failed for {fund_code}: {estimate_exc}")
        return {
            'message': 'Fund added to watchlist',
            'fund_code': fund_code,
            'sort_order': new_order,
            'estimate': estimate_result,
        }
    except Exception as e:
        db.rollback()
        raise ServiceError({'error': str(e)}, 500)


def remove_from_watchlist(db, fund_code):
    fund_code = normalize_fund_code(fund_code)
    """从自选列表移除基金"""

    item = db.query(FundWatchlist).filter(FundWatchlist.fund_code == fund_code).first()
    if not item:
        raise ServiceError({'error': 'Fund not in watchlist'}, 404)

    try:
        db.delete(item)
        db.commit()
        return {'message': 'Fund removed from watchlist', 'fund_code': fund_code}
    except Exception as e:
        db.rollback()
        raise ServiceError({'error': str(e)}, 500)


def batch_delete_from_watchlist(db, data):
    """批量删除自选基金"""
    fund_codes = [normalize_fund_code(code) for code in data.get('fund_codes', [])]

    if not fund_codes:
        raise ServiceError({'error': 'Fund codes are required'}, 400)

    try:
        deleted_count = (
            db.query(FundWatchlist)
            .filter(FundWatchlist.fund_code.in_(fund_codes))
            .delete(synchronize_session=False)
        )
        db.commit()
        return {'message': f'Deleted {deleted_count} funds from watchlist', 'deleted_count': deleted_count}
    except Exception as e:
        db.rollback()
        raise ServiceError({'error': str(e)}, 500)


def reorder_watchlist(db, data):
    """
    更新自选基金排序
    请求体格式: { "order": ["000001", "000002", "000003"], "group_id": 1 }
    数组顺序即为排序顺序，索引值作为 sort_order
    group_id 可选，用于同时更新基金的分组
    """
    order = data.get('order', [])
    group_id = data.get('group_id')  # 可选，移动到某个分组

    if not order:
        raise ServiceError({'error': 'Order array is required'}, 400)

    try:
        for index, fund_code in enumerate(order):
            fund_code = normalize_fund_code(fund_code)
            update_data = {'sort_order': index}
            if group_id is not None:
                update_data['group_id'] = group_id if group_id > 0 else None
            db.query(FundWatchlist).filter(FundWatchlist.fund_code == fund_code).update(update_data)
        db.commit()
        return {'message': 'Watchlist reordered successfully'}
    except Exception as e:
        db.rollback()
        raise ServiceError({'error': str(e)}, 500)


def get_groups(db):
    """获取所有分组"""
    groups = db.query(FundWatchlistGroup).order_by(FundWatchlistGroup.sort_order).all()

    result = [{'id': g.id, 'name': g.name, 'sort_order': g.sort_order} for g in groups]

    return {'data': result}


def create_group(db, data):
    """创建新分组"""
    name = data.get('name', '').strip()

    if not name:
        raise ServiceError({'error': 'Group name is required'}, 400)

    # 获取最大排序值
    max_order = db.query(FundWatchlistGroup).order_by(FundWatchlistGroup.sort_order.desc()).first()
    new_order = (max_order.sort_order + 1) if max_order else 0

    new_group = FundWatchlistGroup(name=name, sort_order=new_order)

    try:
        db.add(new_group)
        db.commit()
        return {
            'message': 'Group created',
            'group': {'id': new_group.id, 'name': new_group.name, 'sort_order': new_group.sort_order},
        }
    except Exception as e:
        db.rollback()
        raise ServiceError({'error': str(e)}, 500)


def update_group(db, group_id, data):
    """更新分组（重命名）"""
    name = data.get('name', '').strip()

    if not name:
        raise ServiceError({'error': 'Group name is required'}, 400)

    group = db.query(FundWatchlistGroup).filter(FundWatchlistGroup.id == group_id).first()

    if not group:
        raise ServiceError({'error': 'Group not found'}, 404)

    try:
        group.name = name
        db.commit()
        return {'message': 'Group updated', 'group': {'id': group.id, 'name': group.name}}
    except Exception as e:
        db.rollback()
        raise ServiceError({'error': str(e)}, 500)


def delete_group(db, group_id):
    """删除分组（分组内的基金会变为未分组）"""
    group = db.query(FundWatchlistGroup).filter(FundWatchlistGroup.id == group_id).first()

    if not group:
        raise ServiceError({'error': 'Group not found'}, 404)

    try:
        # 将该分组的基金设为未分组
        db.query(FundWatchlist).filter(FundWatchlist.group_id == group_id).update({'group_id': None})
        db.delete(group)
        db.commit()
        return {'message': 'Group deleted'}
    except Exception as e:
        db.rollback()
        raise ServiceError({'error': str(e)}, 500)


def reorder_groups(db, data):
    """更新分组排序"""
    order = data.get('order', [])  # [group_id1, group_id2, ...]

    if not order:
        raise ServiceError({'error': 'Order array is required'}, 400)

    try:
        for index, group_id in enumerate(order):
            db.query(FundWatchlistGroup).filter(FundWatchlistGroup.id == group_id).update(
                {'sort_order': index}
            )
        db.commit()
        return {'message': 'Groups reordered successfully'}
    except Exception as e:
        db.rollback()
        raise ServiceError({'error': str(e)}, 500)


def move_fund_to_group(db, data):
    """移动基金到指定分组"""
    fund_code = normalize_fund_code(data.get('fund_code'))
    group_id = data.get('group_id')  # None 或 0 表示移到未分组

    if not fund_code:
        raise ServiceError({'error': 'Fund code is required'}, 400)

    fund = db.query(FundWatchlist).filter(FundWatchlist.fund_code == fund_code).first()

    if not fund:
        raise ServiceError({'error': 'Fund not in watchlist'}, 404)

    try:
        fund.group_id = group_id if group_id and group_id > 0 else None
        db.commit()
        return {'message': 'Fund moved successfully'}
    except Exception as e:
        db.rollback()
        raise ServiceError({'error': str(e)}, 500)


def refresh_watchlist_estimates(db):
    """
    批量刷新自选基金的实时估值数据
    此接口专门用于快速获取实时估值，不涉及完整基金数据更新
    """

    # 获取所有自选基金代码
    watchlist = db.query(FundWatchlist).all()
    if not watchlist:
        return {'message': 'Watchlist is empty', 'updated': 0}

    fund_codes = [item.fund_code for item in watchlist]
    updated_count = 0
    results = []
    failed_count = 0

    for fund_code in fund_codes:
        try:
            result = gateway.refresh_estimate(db, fund_code)
            if result:
                updated_count += 1
                results.append(result)
            else:
                failed_count += 1
        except Exception as e:
            # 单个基金失败不影响其他
            logger.warning(f"刷新 {fund_code} 估值失败: {e}")
            failed_count += 1

    logger.info(
        "refresh_watchlist_estimates: "
        f"updated={updated_count}, failed={failed_count}, total={len(fund_codes)}"
    )

    try:
        db.commit()
    except Exception as e:
        db.rollback()
        raise ServiceError({'error': str(e)}, 500)

    return {
        'message': f'Updated {updated_count} funds',
        'updated': updated_count,
        'total': len(fund_codes),
        'failed': failed_count,
        'data': results,
    }
