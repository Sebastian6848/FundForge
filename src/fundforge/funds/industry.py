import re
from datetime import datetime

from sqlalchemy.orm import Session

from fundforge.analytics.exposure import (
    _build_industry_tag_from_cached_holdings,
    _build_portfolio_industry_tag,
    _is_a_share_stock_code,
    _is_us_stock_code,
    _market_hint_from_holdings,
    _normalize_stock_code,
    _portfolio_holding_items,
    _safe_ratio,
)
from fundforge.core.json import _json_dumps, _json_loads
from fundforge.data.providers.data_bridge.client import (
    DataServiceClient,
    DataServiceError,
    get_data_service_client,
)
from fundforge.funds.codes import _normalize_fund_code
from fundforge.infrastructure.database.models import (
    FundBasicInfo,
    FundIndustryTag,
    FundPortfolio,
    StockIndustry,
)


def _upsert_stock_industry(db: Session, stock_data: dict):
    code = _normalize_stock_code(stock_data.get('code'))
    if not code:
        return None

    record = db.query(StockIndustry).filter(StockIndustry.stock_code == code).first()
    if not record:
        record = StockIndustry(stock_code=code)
        db.add(record)

    concepts = stock_data.get('concepts')
    if not isinstance(concepts, list):
        concepts = []

    record.stock_name = stock_data.get('name') or record.stock_name
    record.industry = stock_data.get('industry') or record.industry
    record.region = stock_data.get('region') or record.region
    record.concepts_json = _json_dumps(concepts)
    record.source = stock_data.get('source') or 'data_service'
    record.updated_time = datetime.now()
    return record


def _stock_industry_payload(record):
    return {
        'stock_code': record.stock_code,
        'stock_name': record.stock_name,
        'industry': record.industry,
        'region': record.region,
        'concepts': _json_loads(record.concepts_json, []),
        'source': record.source,
        'updated_time': record.updated_time.isoformat() if record.updated_time else None,
    }


def _fetch_stock_industry_batch(db: Session, codes, force_refresh=False, timeout=None):
    normalized_codes = []
    for code in codes or []:
        normalized = _normalize_stock_code(code)
        if normalized and re.match(r'^\d{5,6}$', normalized) and normalized not in normalized_codes:
            normalized_codes.append(normalized)

    if not normalized_codes:
        return {}, []

    industry_map = {}
    failed_codes = []
    chunk_size = 100
    client = DataServiceClient(timeout=timeout if timeout is not None else (8.0 if force_refresh else 4.0))
    for index in range(0, len(normalized_codes), chunk_size):
        chunk = normalized_codes[index : index + chunk_size]
        try:
            payload = client.get_stock_references(chunk)
            ds_data = payload.get('data', {}) if isinstance(payload, dict) else {}
            ds_items = ds_data.get('items', []) if isinstance(ds_data, dict) else []
            success_codes = set()
            for result in ds_items:
                if not isinstance(result, dict) or not result.get('success'):
                    continue
                stock_data = result.get('data') if isinstance(result.get('data'), dict) else {}
                record = _upsert_stock_industry(db, stock_data)
                if record:
                    industry_map[record.stock_code] = _stock_industry_payload(record)
                    success_codes.add(record.stock_code)
            failed_codes.extend(code for code in chunk if code not in success_codes)
        except DataServiceError as exc:
            print(f"stock industry dictionary: DataService unavailable for {len(chunk)} codes: {exc}")
            failed_codes.extend(chunk)
        except Exception as exc:
            print(f"stock industry dictionary: unexpected error for {len(chunk)} codes: {exc}")
            failed_codes.extend(chunk)

    return industry_map, failed_codes


def _resolve_stock_industries(db: Session, holdings, force_refresh=False, allow_network=False):
    items = _portfolio_holding_items(holdings)
    codes = []
    for item in items:
        code = _normalize_stock_code(item.get('code'))
        if code and code not in codes:
            codes.append(code)

    if not codes:
        return {}, []

    records = db.query(StockIndustry).filter(StockIndustry.stock_code.in_(codes)).all()
    industry_map = {record.stock_code: _stock_industry_payload(record) for record in records}

    # 收集需要网络查询的代码：本地没有行业信息的 A 股和字母代码
    need_network = []
    for code in codes:
        if industry_map.get(code, {}).get('industry'):
            continue
        # A 股（6 位数字）或字母代码都尝试网络查询
        if _is_a_share_stock_code(code) or _is_us_stock_code(code):
            need_network.append(code)

    if allow_network and need_network:
        fetched_map, _ = _fetch_stock_industry_batch(
            db,
            need_network,
            force_refresh=force_refresh,
        )
        industry_map.update(fetched_map)

    # 网络查询后仍未解析的字母代码 → 兜底推断
    for code in codes:
        if industry_map.get(code, {}).get('industry'):
            continue
        if not _is_us_stock_code(code):
            continue
        market_hint = _market_hint_from_holdings(holdings, code)
        record = db.query(StockIndustry).filter(StockIndustry.stock_code == code).first()
        if not record:
            record = StockIndustry(stock_code=code)
            db.add(record)
        record.stock_name = record.stock_name or market_hint.get('name') or code
        record.industry = market_hint.get('industry') or '海外'
        record.region = market_hint.get('region') or 'WW'
        record.source = market_hint.get('source', 'rule.unknown_ticker')
        record.updated_time = datetime.now()
        industry_map[code] = _stock_industry_payload(record)

    unresolved = [code for code in codes if not industry_map.get(code, {}).get('industry')]
    return industry_map, unresolved


def _enhance_portfolio_industries(db: Session, portfolio: dict, force_refresh=False):
    if not isinstance(portfolio, dict):
        return portfolio

    target_keys = ['stock_codes_new', 'stock_codes']
    all_holdings = []
    for key in target_keys:
        all_holdings.extend(_portfolio_holding_items(portfolio.get(key)))

    industry_map, unresolved = _resolve_stock_industries(
        db,
        all_holdings,
        force_refresh=force_refresh,
        allow_network=force_refresh,
    )

    for key in target_keys:
        items = _portfolio_holding_items(portfolio.get(key))
        if not items:
            continue
        enhanced = []
        for item in items:
            info = industry_map.get(item.get('code'), {})
            enhanced.append(
                {
                    **item,
                    'industry': info.get('industry'),
                    'region': info.get('region'),
                    'concepts': info.get('concepts') or [],
                }
            )
        portfolio[key] = enhanced

    portfolio['industry_unresolved_codes'] = unresolved
    portfolio['industry_tag'] = _build_portfolio_industry_tag(portfolio)
    return portfolio


def _upsert_fund_industry_tag(db: Session, fund_code: str, tag: dict, detail=None, unresolved_count=0):
    fund_code = _normalize_fund_code(fund_code)
    if not fund_code or not tag:
        return None

    record = db.query(FundIndustryTag).filter(FundIndustryTag.fund_code == fund_code).first()
    if not record:
        record = FundIndustryTag(fund_code=fund_code)
        db.add(record)

    record.industry_tag = tag.get('name') or '混合型'
    record.industry_count = int(tag.get('count') or 0)
    record.industry_ratio = _safe_ratio(tag.get('ratio'))
    record.basis = tag.get('basis') or 'mixed'
    record.source = tag.get('source') or 'top_stock_holdings'
    evidence = dict(detail or {})
    evidence['classification'] = {
        key: value for key, value in tag.items() if key not in ('name', 'ratio', 'count')
    }
    record.detail_json = _json_dumps(evidence)
    record.unresolved_count = int(unresolved_count or 0)
    record.updated_time = datetime.now()
    return record


def _save_portfolio_from_holdings_payload(db: Session, fund_code: str, payload: dict):
    data = payload.get('data', {}) if isinstance(payload, dict) else {}
    items = data.get('items', []) if isinstance(data, dict) else []
    if not isinstance(items, list) or not items:
        return None

    stock_items = []
    for item in items:
        if not isinstance(item, dict):
            continue
        code = _normalize_stock_code(item.get('stockCode') or item.get('code'))
        if not code:
            continue
        ratio = item.get('ratio')
        if isinstance(ratio, (int, float)) and 0 < ratio <= 1:
            ratio = round(ratio * 100, 4)
        stock_items.append(
            {
                'code': code,
                'name': item.get('stockName') or item.get('name') or code,
                'market': item.get('market'),
                'ratio': ratio,
            }
        )

    if not stock_items:
        return None

    fund_code = _normalize_fund_code(fund_code)
    record = db.query(FundPortfolio).filter(FundPortfolio.fund_code == fund_code).first()
    if not record:
        record = FundPortfolio(fund_code=fund_code)
        db.add(record)

    record.stock_codes_json = _json_dumps(stock_items)
    record.stock_codes_new_json = _json_dumps(stock_items)
    record.bond_codes_json = _json_dumps(data.get('bondCodes', []) if isinstance(data, dict) else [])
    record.bond_codes_new_json = _json_dumps(data.get('bondCodesNew', []) if isinstance(data, dict) else [])
    record.updated_time = datetime.now()
    return record


def _refresh_fund_industry_tag(
    db: Session,
    fund_code: str,
    fetch_holdings_if_missing=False,
    force_stock_refresh=False,
    allow_stock_network=False,
):
    fund_code = _normalize_fund_code(fund_code)
    if not fund_code:
        return None

    portfolio = db.query(FundPortfolio).filter(FundPortfolio.fund_code == fund_code).first()
    if not portfolio and fetch_holdings_if_missing:
        try:
            payload = get_data_service_client().get_fund_holdings(fund_code)
            portfolio = _save_portfolio_from_holdings_payload(db, fund_code, payload)
        except Exception as exc:
            print(f"fund industry tag: holdings fetch failed for {fund_code}: {exc}")

    basic = db.query(FundBasicInfo).filter(FundBasicInfo.fund_code == fund_code).first()
    if not portfolio:
        tag = _build_portfolio_industry_tag(
            {
                'fund_name': basic.fund_name if basic else None,
                'fund_type': basic.fund_type if basic else None,
            }
        )
        return _upsert_fund_industry_tag(
            db, fund_code, tag, detail={'reason': 'missing_holdings'}, unresolved_count=0
        )

    raw_holdings = _json_loads(portfolio.stock_codes_new_json, []) or _json_loads(
        portfolio.stock_codes_json, []
    )
    holding_items = _portfolio_holding_items(raw_holdings)
    industry_map, unresolved = _resolve_stock_industries(
        db,
        holding_items,
        force_refresh=force_stock_refresh,
        allow_network=allow_stock_network or force_stock_refresh,
    )

    enhanced = []
    for item in holding_items:
        info = industry_map.get(item.get('code'), {})
        enhanced.append(
            {
                **item,
                'industry': info.get('industry'),
                'region': info.get('region'),
                'concepts': info.get('concepts') or [],
            }
        )

    tag = _build_portfolio_industry_tag(
        {
            'stock_codes_new': enhanced,
            'fund_name': basic.fund_name if basic else None,
            'fund_type': basic.fund_type if basic else None,
        }
    )
    industry_counts = {}
    for item in enhanced:
        industry = item.get('industry')
        if not industry:
            continue
        bucket = industry_counts.setdefault(industry, {'count': 0, 'ratio': 0.0})
        bucket['count'] += 1
        bucket['ratio'] += _safe_ratio(item.get('ratio'))

    return _upsert_fund_industry_tag(
        db,
        fund_code,
        tag,
        detail={'industries': industry_counts},
        unresolved_count=len(unresolved),
    )


def _screening_industry_context(db: Session, fund_codes):
    codes = [str(code) for code in fund_codes if code]
    if not codes:
        return {}

    persisted = db.query(FundIndustryTag).filter(FundIndustryTag.fund_code.in_(codes)).all()
    tag_map = {
        item.fund_code: {
            'name': item.industry_tag,
            'ratio': item.industry_ratio,
            'count': item.industry_count,
            'basis': item.basis,
            'source': item.source,
        }
        for item in persisted
    }
    missing_codes = [code for code in codes if code not in tag_map]
    if not missing_codes:
        return tag_map

    portfolios = db.query(FundPortfolio).filter(FundPortfolio.fund_code.in_(missing_codes)).all()
    portfolio_map = {item.fund_code: item for item in portfolios}

    stock_codes = set()
    for portfolio in portfolios:
        raw_holdings = _json_loads(portfolio.stock_codes_new_json, []) or _json_loads(
            portfolio.stock_codes_json, []
        )
        for item in _portfolio_holding_items(raw_holdings):
            code = item.get('code')
            if code:
                stock_codes.add(code)

    industry_lookup = {}
    if stock_codes:
        records = db.query(StockIndustry).filter(StockIndustry.stock_code.in_(stock_codes)).all()
        industry_lookup = {
            record.stock_code: {
                'industry': record.industry,
                'stock_name': record.stock_name,
            }
            for record in records
        }

    for fund_code, portfolio in portfolio_map.items():
        raw_holdings = _json_loads(portfolio.stock_codes_new_json, []) or _json_loads(
            portfolio.stock_codes_json, []
        )
        basic = db.query(FundBasicInfo).filter(FundBasicInfo.fund_code == fund_code).first()
        tag = _build_industry_tag_from_cached_holdings(
            raw_holdings,
            industry_lookup,
            fund_name=basic.fund_name if basic else None,
            fund_type=basic.fund_type if basic else None,
        )
        tag_map[fund_code] = tag
        _upsert_fund_industry_tag(db, fund_code, tag, detail={'source': 'screening_cache_backfill'})
    return tag_map


def _build_fund_industry_exposure(db: Session, fund_code: str, force_refresh=False):
    fund_code = _normalize_fund_code(fund_code)
    portfolio = db.query(FundPortfolio).filter(FundPortfolio.fund_code == fund_code).first()
    if not portfolio:
        return None

    holdings = _json_loads(portfolio.stock_codes_new_json, []) or _json_loads(portfolio.stock_codes_json, [])
    holding_items = _portfolio_holding_items(holdings)
    industry_map, unresolved = _resolve_stock_industries(
        db,
        holding_items,
        force_refresh=force_refresh,
        allow_network=force_refresh,
    )

    exposure = {}
    enriched_holdings = []
    for item in holding_items:
        code = item.get('code')
        info = industry_map.get(code, {})
        industry = info.get('industry') or '未识别'
        ratio = _safe_ratio(item.get('ratio'))
        enriched_item = {
            **item,
            'industry': info.get('industry'),
            'region': info.get('region'),
            'concepts': info.get('concepts') or [],
        }
        enriched_holdings.append(enriched_item)
        if not info.get('industry'):
            industry = '未识别'

        bucket = exposure.setdefault(
            industry,
            {
                'industry': industry,
                'ratio': 0.0,
                'count': 0,
                'stocks': [],
            },
        )
        bucket['ratio'] += ratio
        bucket['count'] += 1
        bucket['stocks'].append(
            {
                'code': code,
                'name': item.get('name'),
                'ratio': ratio,
            }
        )

    exposure_items = sorted(exposure.values(), key=lambda item: (item['ratio'], item['count']), reverse=True)
    for item in exposure_items:
        item['ratio'] = round(item['ratio'], 2)

    basic = db.query(FundBasicInfo).filter(FundBasicInfo.fund_code == fund_code).first()
    result = {
        'fund_code': fund_code,
        'holdings': enriched_holdings,
        'industries': exposure_items,
        'industry_tag': _build_portfolio_industry_tag(
            {
                'stock_codes_new': enriched_holdings,
                'fund_name': basic.fund_name if basic else fund_code,
                'fund_type': basic.fund_type if basic else None,
            }
        ),
        'unresolved_codes': unresolved,
        'updated_time': datetime.now().isoformat(),
    }
    _upsert_fund_industry_tag(
        db,
        fund_code,
        result['industry_tag'],
        detail={'industries': exposure_items},
        unresolved_count=len(unresolved),
    )
    return result


def _sync_fund_industry_response(db: Session, fund_code: str, data: dict, source='fund_detail_response'):
    if not isinstance(data, dict):
        return data

    basic_info = data.get('basic_info', {}) if isinstance(data.get('basic_info'), dict) else {}
    portfolio = data.get('portfolio') if isinstance(data.get('portfolio'), dict) else None
    if portfolio:
        enriched_portfolio = dict(portfolio)
        enriched_portfolio['fund_name'] = basic_info.get('fund_name') or enriched_portfolio.get('fund_name')
        enriched_portfolio['fund_type'] = basic_info.get('fund_type') or enriched_portfolio.get('fund_type')
        enriched_portfolio = _enhance_portfolio_industries(db, enriched_portfolio)
        data['portfolio'] = enriched_portfolio
        tag = enriched_portfolio.get('industry_tag')
        if tag:
            _upsert_fund_industry_tag(
                db,
                fund_code,
                tag,
                detail={'source': source},
                unresolved_count=len(enriched_portfolio.get('industry_unresolved_codes') or []),
            )
            data['fund_industry_tag'] = tag

    persisted_tag = db.query(FundIndustryTag).filter(FundIndustryTag.fund_code == fund_code).first()
    if persisted_tag:
        data['fund_industry_tag'] = {
            'name': persisted_tag.industry_tag,
            'ratio': persisted_tag.industry_ratio,
            'count': persisted_tag.industry_count,
            'basis': persisted_tag.basis,
            'source': persisted_tag.source,
        }

    return data
