import re
import time
from datetime import datetime

import requests

from fundforge.analytics.exposure import (
    _is_a_share_stock_code,
    _normalize_stock_code,
    _portfolio_holding_items,
)
from fundforge.core.json import _json_dumps, _json_loads
from fundforge.funds.codes import _normalize_fund_code
from fundforge.funds.industry import (
    _fetch_stock_industry_batch,
    _refresh_fund_industry_tag,
)
from fundforge.infrastructure.database.models import (
    FundBasicInfo,
    FundIndustryTag,
    FundPortfolio,
    StockIndustry,
)
from fundforge.jobs.state import _set_screening_progress


def _fund_codes_needing_industry_refresh(db, candidate_codes=None, force=False):
    query = db.query(FundBasicInfo.fund_code)
    if candidate_codes is not None:
        codes = [_normalize_fund_code(code) for code in candidate_codes if _normalize_fund_code(code)]
        if not codes:
            return []
        query = query.filter(FundBasicInfo.fund_code.in_(codes))

    basic_codes = [row[0] for row in query.all() if row[0]]
    if force:
        return basic_codes

    tag_rows = (
        db.query(FundIndustryTag).filter(FundIndustryTag.fund_code.in_(basic_codes)).all()
        if basic_codes
        else []
    )
    tag_map = {row.fund_code: row for row in tag_rows}

    result = []
    for code in basic_codes:
        tag = tag_map.get(code)
        if not tag:
            result.append(code)
            continue
        if not tag.industry_tag:
            result.append(code)
            continue
        if tag.basis == 'mixed' and tag.source == 'top_stock_holdings' and (tag.industry_count or 0) <= 0:
            result.append(code)
    return result


def _collect_stock_codes_from_portfolios(db, fund_codes=None):
    query = db.query(FundPortfolio)
    if fund_codes is not None:
        codes = [_normalize_fund_code(code) for code in fund_codes if _normalize_fund_code(code)]
        if not codes:
            return []
        query = query.filter(FundPortfolio.fund_code.in_(codes))

    stock_codes = []
    for portfolio in query.all():
        raw_holdings = _json_loads(portfolio.stock_codes_new_json, []) or _json_loads(
            portfolio.stock_codes_json, []
        )
        for item in _portfolio_holding_items(raw_holdings):
            code = _normalize_stock_code(item.get('code'))
            if code and code not in stock_codes:
                stock_codes.append(code)
    return stock_codes


def warm_stock_industry_dictionary(db, fund_codes=None, force=False, limit=None):
    stock_codes = _collect_stock_codes_from_portfolios(db, fund_codes)
    if limit is not None:
        try:
            limit = max(1, int(limit))
            stock_codes = stock_codes[:limit]
        except (TypeError, ValueError):
            pass

    if not stock_codes:
        return {'total': 0, 'cached': 0, 'fetched': 0, 'failed': 0}

    records = db.query(StockIndustry).filter(StockIndustry.stock_code.in_(stock_codes)).all()
    cached_codes = {record.stock_code for record in records if record.industry and not force}
    missing_codes = [code for code in stock_codes if force or code not in cached_codes]
    if not missing_codes:
        return {'total': len(stock_codes), 'cached': len(cached_codes), 'fetched': 0, 'failed': 0}

    fetched_map, failed_codes = _fetch_stock_industry_batch(
        db,
        missing_codes,
        force_refresh=force,
        timeout=8.0 if force else 5.0,
    )
    db.commit()
    return {
        'total': len(stock_codes),
        'cached': len(cached_codes),
        'fetched': len(fetched_map),
        'failed': len(failed_codes),
    }


def _akshare_row_value(row, fallback_index, *names):
    for name in names:
        try:
            value = row.get(name)
            if value is not None:
                return value
        except Exception:
            pass
    try:
        return row.iloc[fallback_index]
    except Exception:
        return None


def build_stock_industry_dictionary_from_akshare(db, force=False, board_limit=None, stock_limit=None):
    try:
        import akshare as ak
    except Exception as exc:
        raise RuntimeError(f"akshare not available: {exc}")

    try:
        board_limit = int(board_limit) if board_limit else None
    except (TypeError, ValueError):
        board_limit = None
    try:
        stock_limit = int(stock_limit) if stock_limit else None
    except (TypeError, ValueError):
        stock_limit = None

    hk_result = build_hk_stock_industry_dictionary_from_eastmoney(db, force=force)

    try:
        result = _build_stock_industry_dictionary_from_sina(
            db,
            ak,
            force=force,
            board_limit=board_limit,
            stock_limit=stock_limit,
        )
        result['source'] = 'akshare.sina.sector'
        result['hk'] = hk_result
        return result
    except Exception as exc:
        print(f"akshare sina industry dictionary failed, fallback to eastmoney: {exc}", flush=True)
        board_df = ak.stock_board_industry_name_em()
        result = _build_stock_industry_dictionary_from_em_boards(
            db,
            ak,
            board_df,
            force=force,
            board_limit=board_limit,
            stock_limit=stock_limit,
        )
        result['source'] = 'akshare.eastmoney.industry_board'
        result['hk'] = hk_result
        return result


def build_hk_stock_industry_dictionary_from_eastmoney(db, force=False, page_size=500):
    url = 'https://datacenter.eastmoney.com/securities/api/data/v1/get'
    columns = 'SECUCODE,SECURITY_CODE,ORG_NAME,ORG_EN_ABBR,BELONG_INDUSTRY,REG_PLACE'
    updated = 0
    skipped = 0
    fetched = 0
    failed_pages = 0
    page = 1
    total_pages = None

    while total_pages is None or page <= total_pages:
        params = {
            'reportName': 'RPT_HKF10_INFO_ORGPROFILE',
            'columns': columns,
            'quoteColumns': '',
            'pageNumber': str(page),
            'pageSize': str(page_size),
            'sortTypes': '',
            'sortColumns': '',
            'source': 'F10',
            'client': 'PC',
            'v': str(int(time.time() * 1000)),
        }
        try:
            response = requests.get(url, params=params, timeout=12)
            response.raise_for_status()
            payload = response.json()
            result = payload.get('result') if isinstance(payload, dict) else {}
            rows = result.get('data') if isinstance(result, dict) else []
            if total_pages is None:
                total_pages = int(result.get('pages') or 0) if isinstance(result, dict) else 0
            if not rows:
                break
        except Exception as exc:
            failed_pages += 1
            print(f"eastmoney hk industry dictionary: failed page {page}: {exc}", flush=True)
            break

        for row in rows:
            if not isinstance(row, dict):
                continue
            stock_code = _normalize_stock_code(row.get('SECURITY_CODE'))
            if not stock_code or not re.match(r'^\d{5}$', stock_code):
                continue
            industry = str(row.get('BELONG_INDUSTRY') or '').strip()
            if not industry:
                continue
            fetched += 1

            record = db.query(StockIndustry).filter(StockIndustry.stock_code == stock_code).first()
            if not record:
                record = StockIndustry(stock_code=stock_code)
                db.add(record)
            elif record.industry and not force:
                skipped += 1
                continue

            record.stock_name = str(row.get('ORG_NAME') or record.stock_name or '')
            record.industry = industry
            record.region = str(row.get('REG_PLACE') or record.region or '')
            concepts = _json_loads(record.concepts_json, [])
            if industry not in concepts:
                concepts.append(industry)
            record.concepts_json = _json_dumps(concepts[:20])
            record.source = 'eastmoney.hk.company_profile'
            record.updated_time = datetime.now()
            updated += 1

        if page % 5 == 0:
            db.commit()
        page += 1

    db.commit()
    return {
        'fetched': fetched,
        'created_or_updated': updated,
        'skipped': skipped,
        'failed_pages': failed_pages,
        'pages': total_pages or 0,
    }


def _build_stock_industry_dictionary_from_em_boards(
    db, ak, board_df, force=False, board_limit=None, stock_limit=None
):
    if board_df is None or getattr(board_df, 'empty', True):
        return {'boards': 0, 'stocks': 0, 'created_or_updated': 0, 'skipped': 0, 'failed_boards': 0}

    boards = []
    for _, row in board_df.iterrows():
        name = _akshare_row_value(row, 1, '板块名称', '行业名称', '名称', 'name')
        code = _akshare_row_value(row, 0, '板块代码', '代码', 'code')
        if name:
            boards.append({'name': str(name), 'code': str(code or '')})
    if board_limit:
        boards = boards[:board_limit]

    updated = 0
    skipped = 0
    seen_stocks = set()
    failed_boards = 0
    for index, board in enumerate(boards, 1):
        if stock_limit and len(seen_stocks) >= stock_limit:
            break
        try:
            cons_df = ak.stock_board_industry_cons_em(symbol=board['name'])
        except Exception as exc:
            failed_boards += 1
            print(f"akshare stock industry dictionary: failed board {board['name']}: {exc}", flush=True)
            continue
        if cons_df is None or getattr(cons_df, 'empty', True):
            continue

        for _, stock_row in cons_df.iterrows():
            if stock_limit and len(seen_stocks) >= stock_limit:
                break
            stock_code = _normalize_stock_code(_akshare_row_value(stock_row, 1, '代码', '股票代码', 'code'))
            if not stock_code or not re.match(r'^\d{6}$', stock_code):
                continue
            stock_name = _akshare_row_value(stock_row, 2, '名称', '股票名称', 'name')
            if stock_code in seen_stocks:
                continue
            seen_stocks.add(stock_code)

            record = db.query(StockIndustry).filter(StockIndustry.stock_code == stock_code).first()
            if not record:
                record = StockIndustry(stock_code=stock_code)
                db.add(record)
            elif record.industry and not force:
                skipped += 1
                continue

            record.stock_name = str(stock_name or record.stock_name or '')
            record.industry = board['name']
            record.region = record.region or ''
            concepts = _json_loads(record.concepts_json, [])
            if board['name'] not in concepts:
                concepts.append(board['name'])
            record.concepts_json = _json_dumps(concepts[:20])
            record.source = 'akshare.eastmoney.industry_board'
            record.updated_time = datetime.now()
            updated += 1

        if index % 10 == 0:
            db.commit()

    db.commit()
    return {
        'boards': len(boards),
        'stocks': len(seen_stocks),
        'created_or_updated': updated,
        'skipped': skipped,
        'failed_boards': failed_boards,
    }


def _build_stock_industry_dictionary_from_sina(db, ak, force=False, board_limit=None, stock_limit=None):
    board_df = ak.stock_sector_spot()
    if board_df is None or getattr(board_df, 'empty', True):
        return {'boards': 0, 'stocks': 0, 'created_or_updated': 0, 'skipped': 0, 'failed_boards': 0}

    boards = []
    for _, row in board_df.iterrows():
        label = row.get('label') if hasattr(row, 'get') else None
        name = _akshare_row_value(row, 1, '行业', '板块', 'name')
        if label and name:
            boards.append({'label': str(label), 'name': str(name)})
    if board_limit:
        boards = boards[:board_limit]

    updated = 0
    skipped = 0
    seen_stocks = set()
    failed_boards = 0
    for index, board in enumerate(boards, 1):
        if stock_limit and len(seen_stocks) >= stock_limit:
            break
        try:
            cons_df = ak.stock_sector_detail(sector=board['label'])
        except Exception as exc:
            failed_boards += 1
            print(f"akshare sina industry dictionary: failed board {board['name']}: {exc}", flush=True)
            continue
        if cons_df is None or getattr(cons_df, 'empty', True):
            continue

        for _, stock_row in cons_df.iterrows():
            if stock_limit and len(seen_stocks) >= stock_limit:
                break
            stock_code = _normalize_stock_code(stock_row.get('code') if hasattr(stock_row, 'get') else None)
            if not stock_code or not re.match(r'^\d{6}$', stock_code):
                continue
            stock_name = stock_row.get('name') if hasattr(stock_row, 'get') else None
            if stock_code in seen_stocks:
                continue
            seen_stocks.add(stock_code)

            record = db.query(StockIndustry).filter(StockIndustry.stock_code == stock_code).first()
            if not record:
                record = StockIndustry(stock_code=stock_code)
                db.add(record)
            elif record.industry and not force:
                skipped += 1
                continue

            record.stock_name = str(stock_name or record.stock_name or '')
            record.industry = board['name']
            record.region = record.region or ''
            concepts = _json_loads(record.concepts_json, [])
            if board['name'] not in concepts:
                concepts.append(board['name'])
            record.concepts_json = _json_dumps(concepts[:20])
            record.source = 'akshare.sina.sector'
            record.updated_time = datetime.now()
            updated += 1

        if index % 10 == 0:
            db.commit()

    db.commit()
    return {
        'boards': len(boards),
        'stocks': len(seen_stocks),
        'created_or_updated': updated,
        'skipped': skipped,
        'failed_boards': failed_boards,
    }


def batch_refresh_fund_industry_tags(
    db,
    fund_codes=None,
    task_id=None,
    force=False,
    limit=None,
    build_full_dictionary=False,
    allow_missing_stock_network=False,
):
    codes = _fund_codes_needing_industry_refresh(db, fund_codes, force=force)
    if limit is not None:
        try:
            limit = max(1, int(limit))
            codes = codes[:limit]
        except (TypeError, ValueError):
            pass

    total = len(codes)
    if total == 0:
        return {'success_count': 0, 'fail_count': 0, 'total': 0}

    full_dictionary_result = None
    full_dictionary_ok = False
    if build_full_dictionary:
        _set_screening_progress(
            db,
            task_id,
            message='构建全市场股票行业字典...',
            target_count=total,
            current_count=0,
            success_count=0,
            fail_count=0,
            current_item='',
        )
        try:
            full_dictionary_result = build_stock_industry_dictionary_from_akshare(db)
            full_dictionary_ok = True
            print(f"[stock industry dictionary] akshare full build: {full_dictionary_result}", flush=True)
        except Exception as exc:
            print(f"[stock industry dictionary] akshare full build failed: {exc}", flush=True)

    _set_screening_progress(
        db,
        task_id,
        message='读取本地股票行业字典...',
        target_count=total,
        current_count=0,
        success_count=0,
        fail_count=0,
        current_item='',
    )
    dictionary_result = {
        'portfolio_stock_total': len(_collect_stock_codes_from_portfolios(db, codes)),
        'mapped_stock_total': db.query(StockIndustry)
        .filter(
            StockIndustry.industry.isnot(None),
            StockIndustry.industry != '',
        )
        .count(),
    }
    print(f"[industry dictionary] local lookup: {dictionary_result}", flush=True)

    if allow_missing_stock_network and (not build_full_dictionary or full_dictionary_ok):
        portfolio_stock_codes = _collect_stock_codes_from_portfolios(db, codes)
        mapped_rows = (
            db.query(StockIndustry)
            .filter(
                StockIndustry.stock_code.in_(portfolio_stock_codes),
                StockIndustry.industry.isnot(None),
                StockIndustry.industry != '',
            )
            .all()
            if portfolio_stock_codes
            else []
        )
        mapped_codes = {row.stock_code for row in mapped_rows}
        missing_stock_codes = [code for code in portfolio_stock_codes if code not in mapped_codes]
        missing_a_share_codes = [code for code in missing_stock_codes if _is_a_share_stock_code(code)]
        skipped_non_a_share = len(missing_stock_codes) - len(missing_a_share_codes)
        if missing_a_share_codes:
            _set_screening_progress(
                db,
                task_id,
                message=f'批量补充缺失A股行业({len(missing_a_share_codes)}只)...',
                target_count=total,
                current_count=0,
                success_count=0,
                fail_count=0,
                current_item='',
            )
            fetched_map, failed_codes = _fetch_stock_industry_batch(
                db,
                missing_a_share_codes,
                force_refresh=False,
                timeout=5.0,
            )
            db.commit()
            print(
                f"[industry dictionary] missing A-share stocks fetched: "
                f"{len(fetched_map)}/{len(missing_a_share_codes)} "
                f"(failed {len(failed_codes)}, skipped non-A-share {skipped_non_a_share})",
                flush=True,
            )
        elif missing_stock_codes:
            print(
                f"[industry dictionary] skipped {skipped_non_a_share} non-A-share/unrecognized holding codes "
                "for stock industry lookup",
                flush=True,
            )
    elif allow_missing_stock_network and build_full_dictionary and not full_dictionary_ok:
        print(
            "[industry dictionary] skip missing stock network fetch because akshare full build failed; "
            "using local stock_industry only",
            flush=True,
        )

    success = 0
    fail = 0
    _set_screening_progress(
        db,
        task_id,
        message='刷新基金行业标签...',
        target_count=total,
        current_count=0,
        success_count=0,
        fail_count=0,
        current_item='',
    )

    for index, code in enumerate(codes, 1):
        _set_screening_progress(
            db,
            task_id,
            current_count=index,
            current_item=code,
        )
        try:
            tag = _refresh_fund_industry_tag(
                db,
                code,
                fetch_holdings_if_missing=True,
                force_stock_refresh=False,
                allow_stock_network=False,
            )
            if tag:
                success += 1
            else:
                fail += 1
        except Exception as exc:
            print(f"batch industry tag refresh failed for {code}: {exc}", flush=True)
            fail += 1

        if index % 20 == 0:
            db.commit()
            _set_screening_progress(
                db,
                task_id,
                success_count=success,
                fail_count=fail,
            )

    db.commit()
    _set_screening_progress(
        db,
        task_id,
        success_count=success,
        fail_count=fail,
        current_item='',
    )
    return {'success_count': success, 'fail_count': fail, 'total': total}
