import time
from datetime import datetime
from threading import Lock

from sqlalchemy import desc

from fundforge.core.json import _json_dumps
from fundforge.data.gateway import gateway
from fundforge.funds.codes import _normalize_fund_code
from fundforge.infrastructure.database.models import FundEtfTracking
from fundforge.market.dashboard import (
    _avg,
    _fund_type_matches,
    _median,
    _positive_rate,
    _research_base_rows,
    _research_fund_row,
    _sum,
)


def _refresh_etf_tracking_from_akshare(db, limit=500):
    saved = 0
    now = datetime.now()
    for row in gateway.etf_quotes(limit):
        code = row.pop("fund_code")
        if not code:
            continue
        record = db.query(FundEtfTracking).filter(FundEtfTracking.fund_code == code).first()
        if not record:
            record = FundEtfTracking(fund_code=code)
            db.add(record)
        record.fund_name = str(row.pop("fund_name") or record.fund_name or "")
        record.trade_time = row.pop("trade_time") or now
        record.detail_json = _json_dumps({"fields": row.pop("fields")})
        for key, value in row.items():
            setattr(record, key, value)
        record.updated_time = now
        saved += 1

    return saved


def _build_etf_tracking_from_cache(limit=80):
    funds = []
    for fund in gateway.fund_list(cached_only=True) or []:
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
    source_error = _refresh_quotes(db) if refresh else None
    try:
        perf_data = gateway.etf_performance(max_pages=40, cached_only=not refresh)
    except Exception as exc:
        print(f"ETF performance fetch failed: {exc}", flush=True)
        perf_data = {}
    perf_source = "eastmoney.ranking" if perf_data else None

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
            'net_flow_note': f'ETF 排行榜 {perf_total} 只，行情快照 {live_total} 只。',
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
