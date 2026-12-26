import time
from datetime import datetime, timedelta

from fundforge.analytics.ranking import calculate_same_type_rankings
from fundforge.data.pipelines.industry import (
    _fund_codes_needing_industry_refresh,
    batch_refresh_fund_industry_tags,
)
from fundforge.data.pipelines.nav import (
    _select_nav_candidates,
    update_single_fund_risk_metrics,
)
from fundforge.data.pipelines.snapshots import (
    _fetch_screening_snapshot_items,
    _fund_type_lookup,
    _matches_fund_type,
    _save_screening_snapshot_item,
)
from fundforge.funds.codes import _normalize_fund_code
from fundforge.funds.industry import _refresh_fund_industry_tag
from fundforge.infrastructure.database.models import FundBasicInfo, FundIndustryTag, FundRiskMetrics
from fundforge.jobs.state import TaskInterrupted, _set_screening_progress
from fundforge.market.industry import rebuild_industry_performance_stats


def batch_update_fund_data(
    db,
    fund_types=None,
    limit=None,
    mode='sync_nav',
    task_id=None,
    industry_limit=None,
    tasks=None,
    build_industry_dictionary=True,
):
    """Run the ifund-style screening refresh: local snapshot first, optional candidate NAV sync."""

    tasks = tasks or {}
    update_basic = bool(tasks.get('basic', True))
    calculate_rankings_task = bool(tasks.get('rankings', update_basic))
    calculate_risk_task = bool(tasks.get('risk', mode != 'sync_only'))
    refresh_industry_task = bool(tasks.get('industry', True))
    rebuild_industry_performance_task = bool(tasks.get('industry_performance', refresh_industry_task))

    t0 = time.time()
    print(f"[筛查更新] ========== 开始批量更新 ({mode}) ==========", flush=True)
    try:
        mode = 'sync_only' if mode == 'sync_only' else 'sync_nav'
        _set_screening_progress(db, task_id, status='running', message='获取批量排行...')

        if update_basic:
            fund_list = _fetch_screening_snapshot_items(limit=limit, db=db, task_id=task_id)
        else:
            query = db.query(FundBasicInfo)
            if limit:
                try:
                    query = query.limit(max(1, int(limit)))
                except (TypeError, ValueError):
                    pass
            fund_list = [
                {'code': item.fund_code, 'name': item.fund_name, 'type': item.fund_type}
                for item in query.all()
            ]
        t_lookup_start = time.time()
        type_lookup = _fund_type_lookup()
        print(
            f"[筛查更新] 类型查找表构建: {len(type_lookup)}条 ({time.time() - t_lookup_start:.1f}s)",
            flush=True,
        )

        if fund_types:
            before_filter = len(fund_list)
            fund_list = [
                item
                for item in fund_list
                if _matches_fund_type(
                    item.get('type')
                    or type_lookup.get(_normalize_fund_code(item.get('code')), {}).get('type'),
                    fund_types,
                )
            ]
            print(
                f"[筛查更新] 类型筛选: {before_filter} → {len(fund_list)}只 (筛选条件: {fund_types})",
                flush=True,
            )

        success_count = 0
        fail_count = 0
        total_to_save = len(fund_list)
        if update_basic:
            print(f"[筛查更新] 开始写入基础数据: {total_to_save}只...", flush=True)
            _set_screening_progress(
                db,
                task_id,
                message='写入基础数据...',
                target_count=total_to_save,
                current_count=0,
                success_count=0,
                fail_count=0,
                current_item='',
            )

            for index, fund in enumerate(fund_list, 1):
                fund_code = _normalize_fund_code(fund.get('code', ''))
                if _save_screening_snapshot_item(db, fund, type_lookup):
                    success_count += 1
                else:
                    fail_count += 1

                db.commit()
                _set_screening_progress(
                    db,
                    task_id,
                    current_count=index,
                    current_item=f"{fund_code} - {fund.get('name', '')}",
                    success_count=success_count,
                    fail_count=fail_count,
                )

                if index % 500 == 0:
                    print(
                        f"[筛查更新] 写入进度: {index}/{total_to_save} (成功{success_count}, 失败{fail_count})",
                        flush=True,
                    )

            db.commit()
            print(
                f"[筛查更新] 基础数据写入完成: 成功{success_count}, 失败{fail_count}, 耗时{time.time() - t0:.1f}s",
                flush=True,
            )
        else:
            _set_screening_progress(
                db, task_id, message='跳过基础数据更新...', target_count=total_to_save, current_count=0
            )

        if calculate_rankings_task:
            print("[筛查更新] 开始计算同类排名...", flush=True)
            _set_screening_progress(db, task_id, message='计算同类排名...', current_item='')
            calculate_same_type_rankings(db)
            print("[筛查更新] 同类排名计算完成", flush=True)

        if calculate_risk_task:
            candidates = _select_nav_candidates(db)
            nav_success = 0
            nav_fail = 0
            _set_screening_progress(
                db,
                task_id,
                message='补齐候选净值并计算风险指标...',
                target_count=len(candidates),
                current_count=0,
                success_count=0,
                fail_count=0,
                current_item='',
            )

            for index, fund in enumerate(candidates, 1):
                current_item = f"{fund['code']} - {fund.get('name', '')}"
                _set_screening_progress(
                    db,
                    task_id,
                    current_count=index,
                    current_item=current_item,
                )
                if update_single_fund_risk_metrics(fund['code'], db):
                    nav_success += 1
                else:
                    nav_fail += 1
                _set_screening_progress(
                    db,
                    task_id,
                    success_count=nav_success,
                    fail_count=nav_fail,
                )

            success_count = nav_success
            fail_count = nav_fail

        if refresh_industry_task:
            industry_codes = [
                _normalize_fund_code(item.get('code'))
                for item in fund_list
                if _normalize_fund_code(item.get('code'))
            ]
            industry_result = batch_refresh_fund_industry_tags(
                db,
                fund_codes=industry_codes,
                task_id=task_id,
                force=True,
                limit=industry_limit,
                build_full_dictionary=build_industry_dictionary,
                allow_missing_stock_network=True,
            )
            print(
                f"[screening update] industry tags refreshed: "
                f"{industry_result['success_count']}/{industry_result['total']} "
                f"(fail {industry_result['fail_count']})",
                flush=True,
            )
            success_count = industry_result['success_count']
            fail_count = industry_result['fail_count']
            _set_screening_progress(
                db,
                task_id,
                target_count=industry_result['total'],
                current_count=industry_result['total'],
                success_count=success_count,
                fail_count=fail_count,
                current_item='',
            )

        if rebuild_industry_performance_task:
            _set_screening_progress(db, task_id, message='汇总行业表现...', current_item='')
            rebuild_industry_performance_stats(db)
            db.commit()

        message = f"完成。模式: {mode}, 成功: {success_count}, 失败: {fail_count}"
        _set_screening_progress(
            db,
            task_id,
            status='finished',
            message=message,
            success_count=success_count,
            fail_count=fail_count,
            current_item='',
        )
        return {
            'success': True,
            'total': total_to_save,
            'success_count': success_count,
            'fail_count': fail_count,
        }
    except TaskInterrupted:
        raise
    except Exception as exc:
        db.rollback()
        message = f"更新失败: {exc}"
        _set_screening_progress(db, task_id, status='failed', message=message, error_message=str(exc))
        return {'success': False, 'error': str(exc)}


def batch_fill_risk_metrics(db, task_id):
    """批量补全缺失的风险指标（回撤/波动率/夏普/卡玛）。
    处理那些已有足够净值历史(>=30条)但尚未计算风险指标的基金。
    作为后台任务运行，支持停止信号。"""

    try:
        # 查找所有有基本信息但无风险指标或风险数据过期(>7天)的基金
        cutoff_date = datetime.now() - timedelta(days=7)
        all_basic_codes = set()
        for row in db.query(FundBasicInfo.fund_code).all():
            all_basic_codes.add(row[0])

        risk_codes = set()
        stale_risk_codes = set()
        for row in db.query(
            FundRiskMetrics.fund_code, FundRiskMetrics.sharpe_ratio_1y, FundRiskMetrics.updated_time
        ).all():
            if row.sharpe_ratio_1y is not None:
                risk_codes.add(row.fund_code)
                # 检查是否过期（超过7天未更新）
                if row.updated_time is None or row.updated_time < cutoff_date:
                    stale_risk_codes.add(row.fund_code)

        missing_risk_codes = all_basic_codes - risk_codes
        # 缺失 + 过期
        need_risk_update_codes = missing_risk_codes | stale_risk_codes
        missing_industry_codes = set(_fund_codes_needing_industry_refresh(db, all_basic_codes, force=False))
        missing_codes = sorted(need_risk_update_codes | missing_industry_codes)
        industry_tag_count = db.query(FundIndustryTag.fund_code).count()

        print(
            f"[补充风险] 待处理: {len(missing_codes)}只 (缺风险:{len(missing_risk_codes)}, 过期风险:{len(stale_risk_codes)}, 缺行业:{len(missing_industry_codes)}, 总计:{len(all_basic_codes)}, 有风险:{len(risk_codes)}, 行业标签:{industry_tag_count})",
            flush=True,
        )

        if not missing_codes:
            print("[补充风险] 无需补充，所有基金已有风险指标", flush=True)
            rebuild_industry_performance_stats(db)
            db.commit()
            _set_screening_progress(db, task_id, status="finished", message="所有基金已有风险指标")
            return {'success': True, 'total': 0, 'message': '所有基金已有风险指标'}

        _set_screening_progress(
            db,
            task_id,
            status='running',
            message='补充风险指标...',
            target_count=len(missing_codes),
            current_count=0,
            success_count=0,
            fail_count=0,
        )

        success = 0
        fail = 0
        for idx, code in enumerate(missing_codes, 1):
            current_item = f"{code}"

            if code in missing_risk_codes or code in stale_risk_codes:
                ok = update_single_fund_risk_metrics(code, db)
            else:
                ok = _refresh_fund_industry_tag(db, code, fetch_holdings_if_missing=True) is not None

            if ok:
                success += 1
            else:
                fail += 1

            db.commit()
            _set_screening_progress(
                db,
                task_id,
                current_count=idx,
                current_item=current_item,
                success_count=success,
                fail_count=fail,
            )

            if idx % 100 == 0:
                print(f"[补充风险] 进度: {idx}/{len(missing_codes)} (成功{success}, 失败{fail})", flush=True)

        rebuild_industry_performance_stats(db)
        db.commit()

        print(f"[补充风险] 完成: 成功{success}, 失败{fail}", flush=True)
        _set_screening_progress(
            db,
            task_id,
            status='finished',
            message=f"补充完成。成功{success}, 失败{fail}",
            success_count=success,
            fail_count=fail,
        )
        return {'success': True, 'success_count': success, 'fail_count': fail}

    except TaskInterrupted:
        raise
    except Exception as e:
        db.rollback()
        print(f"[补充风险] 失败: {e}", flush=True)
        _set_screening_progress(db, task_id, status='failed', message=str(e))
        return {'success': False, 'error': str(e)}
