from datetime import datetime

from fundforge.core.json import _json_loads
from fundforge.infrastructure.database.models import FundBasicInfo, FundScreeningRank
from fundforge.screening.rules import check_4433_rule


def calculate_same_type_rankings(db):
    """
    计算同类型基金的排名百分位
    基于 FundBasicInfo 中的收益数据计算排名，保存到 FundScreeningRank
    """
    # 获取所有有效的基金类型
    fund_types = (
        db.query(FundBasicInfo.fund_type)
        .filter(FundBasicInfo.fund_type.isnot(None), FundBasicInfo.fund_type != '')
        .distinct()
        .all()
    )

    fund_types = [ft[0] for ft in fund_types]
    print(f"[同类排名] 发现 {len(fund_types)} 种基金类型")

    for fund_type in fund_types:
        # 获取该类型的所有基金（包含业绩数据）
        funds = (
            db.query(FundBasicInfo)
            .filter(FundBasicInfo.fund_type == fund_type, FundBasicInfo.performance_json.isnot(None))
            .all()
        )

        if len(funds) < 2:
            continue

        print(f"[同类排名] 处理 {fund_type}: {len(funds)} 只基金")

        # 解析业绩数据
        fund_performances = []
        for fund in funds:
            perf = _json_loads(fund.performance_json, {})
            fund_performances.append(
                {
                    'fund_code': fund.fund_code,
                    'return_1m': perf.get('1_month_return'),
                    'return_3m': perf.get('3_month_return'),
                    'return_6m': perf.get('6_month_return'),
                    'return_1y': perf.get('1_year_return'),
                    'return_2y': perf.get('2_year_return'),
                    'return_3y': perf.get('3_year_return'),
                }
            )

        # 为每个时间段计算排名
        periods = [
            ('return_1m', 'rank_pct_1m'),
            ('return_3m', 'rank_pct_3m'),
            ('return_6m', 'rank_pct_6m'),
            ('return_1y', 'rank_pct_1y'),
            ('return_2y', 'rank_pct_2y'),
            ('return_3y', 'rank_pct_3y'),
        ]

        # 为每只基金创建或更新排名记录
        fund_ranks = {}  # fund_code -> rank data
        for fp in fund_performances:
            fund_ranks[fp['fund_code']] = {}

        for return_field, rank_field in periods:
            # 获取有该时段收益数据的基金
            # 重要：排除收益率为 0、"0.00"、None 的基金
            # 这些通常是成立时间不足导致的缺失数据，而非真实的0%收益
            def is_valid_return(val):
                if val is None:
                    return False
                try:
                    num_val = float(val)
                    # 真实0%收益极其罕见，0值通常表示数据缺失
                    # 允许一个很小的误差范围（如 -0.01% ~ 0.01%）视为可能的真实数据
                    if abs(num_val) < 0.01:
                        return False
                    return True
                except (ValueError, TypeError):
                    return False

            funds_with_data = [
                (fp['fund_code'], float(fp[return_field]))
                for fp in fund_performances
                if is_valid_return(fp[return_field])
            ]

            if len(funds_with_data) < 2:
                continue

            # 按收益率降序排序（收益高排名靠前）
            funds_with_data.sort(key=lambda x: x[1], reverse=True)
            total = len(funds_with_data)

            # 计算每只基金的排名百分位
            for rank_idx, (fund_code, _) in enumerate(funds_with_data, 1):
                rank_pct = round((rank_idx / total) * 100, 2)
                fund_ranks[fund_code][rank_field] = rank_pct

        # 更新数据库
        for fund_code, ranks in fund_ranks.items():
            rank_record = db.query(FundScreeningRank).filter(FundScreeningRank.fund_code == fund_code).first()

            if not rank_record:
                rank_record = FundScreeningRank(fund_code=fund_code)
                db.add(rank_record)

            for field, value in ranks.items():
                setattr(rank_record, field, value)

            # 计算4433法则
            pass_4433 = check_4433_rule(
                ranks.get('rank_pct_1y'),
                ranks.get('rank_pct_2y'),
                ranks.get('rank_pct_3y'),
                None,
                ranks.get('rank_pct_6m'),
                ranks.get('rank_pct_3m'),
            )
            rank_record.pass_4433 = 1 if pass_4433 else 0
            rank_record.updated_time = datetime.now()

    db.commit()
    print("[同类排名] 同类型排名计算完成")
