import json
import re
import time
from datetime import datetime
from threading import Lock

import requests
from sqlalchemy import desc

from fundforge.core.json import _json_dumps
from fundforge.funds.codes import _normalize_fund_code
from fundforge.infrastructure.cache.fund_list import get_fund_list_cache
from fundforge.infrastructure.database.models import FundEtfTracking
from fundforge.market.dashboard import (
    _avg,
    _fund_type_matches,
    _median,
    _positive_rate,
    _research_base_rows,
    _research_fund_row,
    _sum,
    _to_float,
)

_etf_performance_cache = {}  # fund_code -> {name, return_1m, return_3m, return_6m, return_1y, return_3y, ...}


_etf_performance_cache_time = None


def _fetch_etf_performance_from_ranking(max_pages=40):
    """从天天基金排行榜 API 拉取指数型基金，过滤 ETF，缓存业绩数据。

    数据源: fund.eastmoney.com/data/rankhandler.aspx?ft=zs
    返回 ~2,400 只 ETF（来自 4,357 只指数基金，~55% 含"ETF"名称）。
    每页 50 条，40 页 = 2,000 只指数基金 → ~1,100 只 ETF。
    """
    global _etf_performance_cache, _etf_performance_cache_time
    now = datetime.now()
    # 缓存 2 小时（业绩数据一天才变一次）
    if _etf_performance_cache_time and (now - _etf_performance_cache_time).total_seconds() < 7200:
        return _etf_performance_cache

    new_cache = {}
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        'Referer': 'https://fund.eastmoney.com/data/fundranking.html',
    }
    total_etfs = 0

    for page in range(1, max_pages + 1):
        params = {
            'op': 'ph',
            'dt': 'kf',
            'ft': 'zs',
            'rs': '',
            'gs': 0,
            'sc': '1nzf',
            'st': 'desc',
            'sd': '',
            'ed': '',
            'qdii': '',
            'tabSubtype': ',,,,,',
            'pi': str(page),
            'pn': '50',
            'dx': '1',
        }
        try:
            resp = requests.get(
                'https://fund.eastmoney.com/data/rankhandler.aspx',
                params=params,
                headers=headers,
                timeout=12,
            )
            resp.raise_for_status()
            match = re.search(r'var rankData\s*=\s*(\{.*?\});', resp.text, re.DOTALL)
            if not match:
                break
            json_str = re.sub(r'(\w+):', r'"\1":', match.group(1))
            payload = json.loads(json_str)
            rows = payload.get('datas', [])
            if not rows:
                break

            for item in rows:
                parts = item.split(',')
                if len(parts) < 17:
                    continue
                code = _normalize_fund_code(parts[0])
                name = parts[1]
                if not code or 'ETF' not in name:
                    continue
                new_cache[code] = {
                    'fund_code': code,
                    'fund_name': name,
                    'fund_type': 'ETF',
                    'nav': _to_float(parts[4]),
                    'daily_change': _to_float(parts[6]),
                    'return_1w': _to_float(parts[7]),
                    'return_1m': _to_float(parts[8]),
                    'return_3m': _to_float(parts[9]),
                    'return_6m': _to_float(parts[10]),
                    'return_1y': _to_float(parts[11]),
                    'return_2y': _to_float(parts[12]),
                    'return_3y': _to_float(parts[13]),
                    'return_ytd': _to_float(parts[14]),
                    'return_since_inception': _to_float(parts[15]),
                }

            time.sleep(0.25)  # 礼貌间隔
        except Exception as exc:
            print(f'ETF ranking fetch page {page} failed: {exc}', flush=True)
            break

    total_etfs = len(new_cache)
    print(f'ETF ranking: fetched {total_etfs} ETFs from {page} pages', flush=True)
    _etf_performance_cache = new_cache
    _etf_performance_cache_time = now
    return new_cache


def _row_value(row, index, *names):
    for name in names:
        try:
            value = row.get(name)
            if value is not None:
                return value
        except Exception:
            pass
    try:
        return row.iloc[index]
    except Exception:
        return None


def _parse_etf_trade_time(value):
    if value is None or value == '':
        return None
    if isinstance(value, datetime):
        return value
    try:
        num = int(float(value))
        if num > 1000000000:
            return datetime.fromtimestamp(num)
    except Exception:
        pass
    try:
        return datetime.fromisoformat(str(value))
    except Exception:
        return None


def _refresh_etf_tracking_from_akshare(db, limit=500):
    field_names = (
        "f12,f14,f2,f441,f402,f4,f3,f5,f6,f17,f15,f16,f18,f7,f8,f10,f30,f31,f32,f38,f21,f20,f297,f124"
    )
    params = {
        "pn": "1",
        "pz": str(max(limit, 100)),
        "po": "1",
        "np": "1",
        "ut": "bd1d9ddb04089700cf9c27f6f7426281",
        "fltt": "2",
        "invt": "2",
        "fid": "f12",
        "fs": "b:MK0021,b:MK0022,b:MK0023,b:MK0024,b:MK0827",
        "fields": field_names,
    }
    rows = []
    source = 'eastmoney.push2'
    try:
        response = requests.get(
            "https://88.push2.eastmoney.com/api/qt/clist/get",
            params=params,
            timeout=8,
        )
        response.raise_for_status()
        payload = response.json()
        rows = (payload.get('data') or {}).get('diff') or []
    except Exception as direct_exc:
        print(f"ETF tracking: eastmoney direct unavailable: {direct_exc}", flush=True)
        try:
            import akshare as ak

            df = ak.fund_etf_spot_em()
            if df is None or getattr(df, 'empty', True):
                rows = []
            else:
                rows = [
                    {
                        'f12': _row_value(row, 0, '代码'),
                        'f14': _row_value(row, 1, '名称'),
                        'f2': _row_value(row, 2, '最新价'),
                        'f441': _row_value(row, 3, 'IOPV实时估值'),
                        'f402': _row_value(row, 4, '折价率'),
                        'f4': _row_value(row, 5, '涨跌额'),
                        'f3': _row_value(row, 6, '涨跌幅'),
                        'f5': _row_value(row, 7, '成交量'),
                        'f6': _row_value(row, 8, '成交额'),
                        'f8': _row_value(row, 14, '换手率'),
                        'f38': _row_value(row, 32, '最新份额'),
                        'f20': _row_value(row, 34, '总市值'),
                        'f124': _row_value(row, 36, '更新时间'),
                    }
                    for _, row in df.head(limit).iterrows()
                ]
                source = 'akshare.eastmoney'
        except Exception as ak_exc:
            raise RuntimeError(f"eastmoney and akshare unavailable: {direct_exc}; {ak_exc}")

    if not rows:
        return 0

    saved = 0
    now = datetime.now()
    for row in rows[:limit]:
        code = _normalize_fund_code(row.get('f12') if isinstance(row, dict) else _row_value(row, 0, '代码'))
        if not code:
            continue

        record = db.query(FundEtfTracking).filter(FundEtfTracking.fund_code == code).first()
        if not record:
            record = FundEtfTracking(fund_code=code)
            db.add(record)

        record.fund_name = str(row.get('f14') or record.fund_name or '')
        record.latest_price = _to_float(row.get('f2'))
        record.iopv = _to_float(row.get('f441'))
        record.discount_rate = _to_float(row.get('f402'))
        record.change_amount = _to_float(row.get('f4'))
        record.change_percent = _to_float(row.get('f3'))
        record.volume = _to_float(row.get('f5'))
        record.amount = _to_float(row.get('f6'))
        record.turnover_rate = _to_float(row.get('f8'))
        record.fund_share = _to_float(row.get('f38'))
        record.market_value = _to_float(row.get('f20'))
        record.trade_time = _parse_etf_trade_time(row.get('f124')) or now
        record.source = source
        record.detail_json = _json_dumps(
            {
                'fields': field_names.split(','),
            }
        )
        record.updated_time = now
        saved += 1

    return saved


def _build_etf_tracking_from_cache(limit=80):
    funds = []
    for fund in getattr(get_fund_list_cache(), 'fund_list', []) or []:
        name = fund.get('NAME') or fund.get('name') or ''
        code = _normalize_fund_code(fund.get('CODE') or fund.get('code'))
        if code and 'ETF' in name.upper():
            funds.append(
                {
                    'fund_code': code,
                    'fund_name': name,
                    'fund_type': 'ETF',
                    'estimate_change': None,
                    'return_1y': None,
                    'nav_date': None,
                    'source': 'fund_list_cache',
                }
            )

    return {
        'items': funds[:limit],
        'categories': [],
        'summary': {
            'total': len(funds),
            'with_estimate': 0,
            'avg_estimate_change': None,
            'positive_estimate_rate': None,
            'total_amount': None,
            'net_flow_available': False,
            'source': 'fund_list_cache',
            'stale': True,
            'net_flow_note': '已从本地基金列表识别 ETF 池；实时行情需要点击刷新获取东方财富快照。',
        },
    }


_refresh_lock = Lock()
_retry_after = 0.0


def _refresh_quotes(db):
    """Avoid repeated upstream calls during an outage, including simultaneous dashboard reads."""
    global _retry_after
    if not _refresh_lock.acquire(blocking=False):
        return "ETF 行情正在刷新"
    try:
        if time.monotonic() < _retry_after:
            return "ETF 行情暂不可用，请稍后重试"
        try:
            saved = _refresh_etf_tracking_from_akshare(db, limit=800)
            if not saved:
                raise RuntimeError("未收到 ETF 行情")
            db.commit()
        except Exception as exc:
            db.rollback()
            _retry_after = time.monotonic() + 300
            print(f"ETF tracking unavailable: {exc}", flush=True)
            return "ETF 行情暂不可用，五分钟后可重试"
    finally:
        _refresh_lock.release()


def _build_etf_tracking_snapshot(db, limit=80, refresh=False):
    source_error = None
    # P1: 检查数据是否需要刷新（无数据 或 最后更新不是今天）
    existing_count = db.query(FundEtfTracking).count()
    should_refresh = refresh or existing_count == 0
    if not should_refresh and existing_count > 0:
        latest = db.query(FundEtfTracking.updated_time).order_by(desc(FundEtfTracking.updated_time)).first()
        if latest and latest[0]:
            latest_date = latest[0].date() if hasattr(latest[0], 'date') else latest[0]
            if isinstance(latest_date, datetime):
                latest_date = latest_date.date()
            today = datetime.now().date()
            if latest_date < today:
                should_refresh = True
    if should_refresh:
        source_error = _refresh_quotes(db)

    # P1: 从排行榜 API 拉取 ETF 业绩数据（~1,100 只 ETF，含近1月/3月/6月/1年/3年收益）
    perf_data = {}
    perf_source = None
    try:
        perf_data = _fetch_etf_performance_from_ranking(max_pages=40)
        perf_source = 'eastmoney.ranking'
    except Exception as perf_exc:
        print(f'ETF performance fetch failed: {perf_exc}', flush=True)

    rows = (
        db.query(FundEtfTracking).order_by(desc(FundEtfTracking.change_percent)).all()
    )  # 取全部（通常 ~100-800 只），便于合并和统计

    # 如果没有实时行情也没有业绩数据，回退到 fund_list_cache
    if not rows and not perf_data:
        payload = _build_etf_tracking_from_cache(limit=limit)
        payload['summary']['source_error'] = source_error
        return payload

    # 构建 live items，按 code 索引
    live_items = {}
    for row in rows or []:
        live_items[row.fund_code] = {
            'fund_code': row.fund_code,
            'fund_name': row.fund_name,
            'fund_type': 'ETF',
            'latest_price': row.latest_price,
            'iopv': row.iopv,
            'discount_rate': row.discount_rate,
            'estimate_change': row.change_percent,
            'change_percent': row.change_percent,
            'change_amount': row.change_amount,
            'volume': row.volume,
            'amount': row.amount,
            'turnover_rate': row.turnover_rate,
            'fund_share': row.fund_share,
            'market_value': row.market_value,
            'nav_date': row.trade_time.date().isoformat() if row.trade_time else None,
            'updated_time': row.updated_time.isoformat() if row.updated_time else None,
            'source': row.source or 'eastmoney.push2',
            '_has_live': True,
        }

    # 合并：按 code 去重，live+perf 双有 ＞ live only ＞ perf only
    matched = []  # live + perf
    live_only = []
    perf_only = []

    for code in set(list(live_items.keys()) + list(perf_data.keys())):
        live = live_items.get(code, {})
        perf = perf_data.get(code, {})
        if not live and not perf:
            continue
        base = {
            'fund_code': code,
            'fund_name': live.get('fund_name') or perf.get('fund_name') or '',
            'fund_type': 'ETF',
            'estimate_change': live.get('estimate_change') or perf.get('daily_change'),
            'latest_price': live.get('latest_price'),
            'iopv': live.get('iopv'),
            'discount_rate': live.get('discount_rate'),
            'change_percent': live.get('change_percent'),
            'change_amount': live.get('change_amount'),
            'volume': live.get('volume'),
            'amount': live.get('amount'),
            'turnover_rate': live.get('turnover_rate'),
            'fund_share': live.get('fund_share'),
            'market_value': live.get('market_value'),
            'return_1m': perf.get('return_1m'),
            'return_3m': perf.get('return_3m'),
            'return_6m': perf.get('return_6m'),
            'return_1y': perf.get('return_1y'),
            'return_3y': perf.get('return_3y'),
            'return_ytd': perf.get('return_ytd'),
            'daily_change': perf.get('daily_change'),
            'nav_date': live.get('nav_date'),
            'updated_time': live.get('updated_time'),
            'source': live.get('source') or 'eastmoney.ranking',
            '_has_live': bool(live),
            '_has_perf': bool(perf),
        }
        if live and perf:
            matched.append(base)
        elif live:
            live_only.append(base)
        else:
            perf_only.append(base)

    # 排序：live 按涨跌幅降序，perf 按 1年收益降序
    live_only.sort(key=lambda it: -(it.get('estimate_change') or -999))
    perf_only.sort(key=lambda it: -(it.get('return_1y') or -999))
    matched.sort(
        key=lambda it: (
            -(it.get('estimate_change') or -999),
            -(it.get('return_1y') or -999),
        )
    )

    # 展示：交替取 live 和 perf，优先展示 matched + 混合
    half = max(limit // 2, 10)
    live_display = matched + live_only
    perf_display = matched + perf_only
    displayed = (live_display[:half] + perf_display[:half])[:limit]

    # 全量池（用于分类统计）
    all_items = matched + live_only + perf_only

    # 分类统计（基于全量池）
    categories = {}
    for item in all_items:
        name = item.get('fund_name') or ''
        if any(word in name for word in ['债', '货币']):
            category = '债券/货币 ETF'
        elif any(word in name for word in ['港', '纳斯达克', '标普', '日经', '德国', 'QDII']):
            category = '跨境 ETF'
        elif any(word in name for word in ['黄金', '商品', '能源', '豆粕']):
            category = '商品 ETF'
        elif any(
            word in name
            for word in ['医药', '消费', '芯片', '半导体', '证券', '银行', '军工', 'AI', '机器人']
        ):
            category = '行业主题 ETF'
        else:
            category = '宽基/普通指数 ETF'
        stat = categories.setdefault(
            category,
            {
                'category': category,
                'count': 0,
                'estimate_values': [],
                'return_1y_values': [],
                'amount_values': [],
                'volume_values': [],
            },
        )
        stat['count'] += 1
        stat['estimate_values'].append(item.get('estimate_change'))
        stat['return_1y_values'].append(item.get('return_1y'))
        stat['amount_values'].append(item.get('amount'))
        stat['volume_values'].append(item.get('volume'))

    category_items = [
        {
            'category': stat['category'],
            'count': stat['count'],
            'estimate_change_avg': _avg(stat['estimate_values']),
            'return_1y_median': _median(stat['return_1y_values']),
            'amount_total': _sum(stat['amount_values']),
            'net_flow': None,
        }
        for stat in categories.values()
    ]
    category_items.sort(key=lambda item: item['count'], reverse=True)

    latest_update = max(
        (item.get('updated_time') for item in all_items if item.get('updated_time')), default=None
    )
    total_amount = _sum(item.get('amount') for item in all_items)
    live_total = len(live_items)
    perf_total = len(perf_data)
    return {
        'items': displayed,
        'categories': category_items,
        'summary': {
            'total': len(all_items),
            'with_estimate': len(live_items),
            'with_performance': len(perf_data),
            'avg_estimate_change': _avg(item.get('estimate_change') for item in live_items.values()),
            'positive_estimate_rate': _positive_rate(
                item.get('estimate_change') for item in live_items.values()
            ),
            'return_1y_median': _median(item.get('return_1y') for item in perf_data.values()),
            'total_amount': total_amount,
            'net_flow_available': False,
            'source': perf_source or 'funds.db:fund_etf_tracking',
            'source_error': source_error,
            'latest_update': latest_update,
            'net_flow_note': f'ETF 池 {perf_total} 只（来自天天基金排行榜），实时行情 {live_total} 只（来自东方财富）。',
        },
    }


def _build_research_etf_tracking(db, limit=80):
    rows = _research_base_rows(db)
    etf_items = []
    for basic, risk, rank, estimate in rows:
        if _fund_type_matches(basic.fund_type, basic.fund_name, ["ETF", "交易型开放式指数", "指数"]):
            etf_items.append(_research_fund_row(basic, risk, rank, estimate))

    etf_items.sort(
        key=lambda item: (
            item.get("estimate_change") if item.get("estimate_change") is not None else -999,
            item.get("return_1y") if item.get("return_1y") is not None else -999,
        ),
        reverse=True,
    )
    snapshot_count = db.query(FundEtfTracking).count()
    estimate_count = sum(1 for item in etf_items if item.get("estimate_change") is not None)
    if snapshot_count > 0 or not etf_items or estimate_count < max(5, int(len(etf_items) * 0.05)):
        return _build_etf_tracking_snapshot(db, limit=limit)

    category_stats = {}
    for item in etf_items:
        name = item.get("fund_name") or ""
        fund_type = item.get("fund_type") or ""
        if "债" in name or "债" in fund_type:
            category = "债券ETF/指数"
        elif "港" in name or "QDII" in fund_type.upper() or "纳斯达克" in name or "标普" in name:
            category = "跨境ETF/指数"
        elif "黄金" in name or "商品" in name:
            category = "商品ETF/指数"
        elif "行业" in fund_type or any(
            word in name for word in ["医药", "消费", "芯片", "半导体", "证券", "银行", "军工"]
        ):
            category = "行业主题ETF/指数"
        else:
            category = "宽基/普通指数"
        stat = category_stats.setdefault(
            category, {"category": category, "count": 0, "estimate_values": [], "return_1y_values": []}
        )
        stat["count"] += 1
        stat["estimate_values"].append(item.get("estimate_change"))
        stat["return_1y_values"].append(item.get("return_1y"))

    categories = []
    for stat in category_stats.values():
        categories.append(
            {
                "category": stat["category"],
                "count": stat["count"],
                "estimate_change_avg": _avg(stat["estimate_values"]),
                "return_1y_median": _median(stat["return_1y_values"]),
                "net_flow": None,
            }
        )
    categories.sort(key=lambda item: item["count"], reverse=True)

    return {
        "items": etf_items[:limit],
        "categories": categories,
        "summary": {
            "total": len(etf_items),
            "with_estimate": sum(1 for item in etf_items if item.get("estimate_change") is not None),
            "avg_estimate_change": _avg(item.get("estimate_change") for item in etf_items),
            "positive_estimate_rate": _positive_rate(item.get("estimate_change") for item in etf_items),
            "total_amount": None,
            "net_flow_available": False,
            "stale": True,
            "net_flow_note": "当前展示的是基金基础信息中匹配的指数型基金，不含实时行情。点击刷新获取 ETF 实时数据。",
        },
    }
