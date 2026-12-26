import time
from datetime import datetime, timedelta

from fundforge.core.json import _json_dumps
from fundforge.data.providers.data_bridge.client import DataServiceError, get_data_service_client
from fundforge.funds.codes import _normalize_fund_code
from fundforge.funds.industry import _refresh_fund_industry_tag
from fundforge.infrastructure.cache.fund_list import get_fund_list_cache
from fundforge.infrastructure.database.models import FundBasicInfo
from fundforge.jobs.state import _set_screening_progress

SCREENING_SNAPSHOT_TYPES = ['gp', 'hh', 'zq', 'zs', 'qdii', 'fof']


def _fund_type_lookup():
    lookup = {}
    for item in get_fund_list_cache().fund_list:
        code = _normalize_fund_code(item.get('CODE', ''))
        if code:
            lookup[code] = {
                'name': item.get('NAME') or '',
                'type': item.get('TYPE') or '',
            }
    return lookup


def _matches_fund_type(fund_type, selected_types):
    if not selected_types:
        return True
    text = str(fund_type or '')
    return any(str(selected or '') in text for selected in selected_types)


def _snapshot_performance(item):
    return {
        '1_month_return': item.get('return1m'),
        '3_month_return': item.get('return3m'),
        '6_month_return': item.get('return6m'),
        '1_year_return': item.get('return1y'),
        '2_year_return': item.get('return2y'),
        '3_year_return': item.get('return3y'),
        'ytd_return': item.get('ytd'),
        'since_inception_return': item.get('sinceInception'),
    }


def _save_screening_snapshot_item(db, item, type_lookup):
    code = _normalize_fund_code(item.get('code', ''))
    if not code:
        return False

    cached = type_lookup.get(code, {})
    fund_name = item.get('name') or cached.get('name') or code
    fund_type = item.get('type') or cached.get('type') or ''
    performance = _snapshot_performance(item)
    basic_info = {
        'fund_code': code,
        'fund_name': fund_name,
        'fund_type': fund_type,
        'net_worth': item.get('nav'),
        'net_worth_date': item.get('navDate'),
        'fee': item.get('fee'),
        'source': item.get('source'),
    }

    record = db.query(FundBasicInfo).filter(FundBasicInfo.fund_code == code).first()
    if record:
        # 跳过 7 天内已更新的数据，不再全量覆写
        if record.updated_time and (datetime.now() - record.updated_time) < timedelta(days=7):
            return True  # 数据新鲜，跳过
        record.fund_name = fund_name
        record.fund_type = fund_type
        record.return_1y = item.get('return1y')
        record.basic_json = _json_dumps(basic_info)
        record.performance_json = _json_dumps(performance)
        record.updated_time = datetime.now()
    else:
        db.add(
            FundBasicInfo(
                fund_code=code,
                fund_name=fund_name,
                fund_type=fund_type,
                return_1y=item.get('return1y'),
                basic_json=_json_dumps(basic_info),
                performance_json=_json_dumps(performance),
            )
        )

    _refresh_fund_industry_tag(db, code, fetch_holdings_if_missing=False)
    return True


def _fetch_screening_snapshot_items(limit=None, db=None, task_id=None):
    items = []
    max_count = int(limit) if limit else None
    client = get_data_service_client()
    total_types = len(SCREENING_SNAPSHOT_TYPES)
    t0 = time.time()

    print(f"[筛查更新] 开始获取批量排行 (共{total_types}类)...", flush=True)

    for idx, type_code in enumerate(SCREENING_SNAPSHOT_TYPES, 1):
        if max_count and len(items) >= max_count:
            break

        t1 = time.time()
        _set_screening_progress(
            db,
            task_id,
            message=f"获取排行 ({idx}/{total_types}): {type_code}",
            current_count=len(items),
        )

        try:
            payload = client.get_fund_screening_snapshot([type_code], page_size=500, sort='1nzf')
            elapsed = time.time() - t1
        except DataServiceError as e:
            print(f"[筛查更新] {type_code}: DataService错误({time.time() - t1:.1f}s): {e}", flush=True)
            _set_screening_progress(
                db,
                task_id,
                message=f"获取排行 ({idx}/{total_types}): {type_code} 失败, 跳过",
                current_count=len(items),
            )
            continue
        except Exception as e:
            print(f"[筛查更新] {type_code}: 未知错误({time.time() - t1:.1f}s): {e}", flush=True)
            _set_screening_progress(
                db,
                task_id,
                message=f"获取排行 ({idx}/{total_types}): {type_code} 异常, 跳过",
                current_count=len(items),
            )
            continue

        data = payload.get('data', {}) if isinstance(payload, dict) else {}
        page_items = data.get('items', []) if isinstance(data, dict) else []
        failed_pages = data.get('failedPages', []) if isinstance(data, dict) else []
        if failed_pages:
            print(f"[筛查更新] {type_code}: {len(failed_pages)}个失败页: {failed_pages[:3]}", flush=True)

        remaining = None if max_count is None else max_count - len(items)
        new_items = page_items if remaining is None else page_items[:remaining]
        items.extend(new_items)

        print(f"[筛查更新] {type_code}: +{len(new_items)}只 ({elapsed:.1f}s), 累计{len(items)}只", flush=True)

        _set_screening_progress(
            db,
            task_id,
            message=f"获取排行 ({idx}/{total_types}): {type_code} ✓ (+{len(new_items)}, 累计 {len(items)})",
            current_count=len(items),
        )

    print(f"[筛查更新] 批量排行获取完成: {len(items)}只, 耗时{time.time() - t0:.1f}s", flush=True)
    return items
