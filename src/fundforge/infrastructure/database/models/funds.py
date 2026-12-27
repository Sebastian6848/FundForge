from datetime import datetime

from sqlalchemy import Column, DateTime, Float, Integer, LargeBinary, String, Text, UniqueConstraint

from .base import Base


class FundBasicInfo(Base):
    """
    基金基础信息表
    数据来源: pingzhongdata.js API
    """

    __tablename__ = 'fund_basic_info'

    id = Column(Integer, primary_key=True, autoincrement=True)
    fund_code = Column(String(6), unique=True, nullable=False, index=True)
    fund_name = Column(String(100), nullable=False)
    fund_type = Column(String(50), index=True)  # 基金类型
    original_rate = Column(Float)  # 原始费率
    current_rate = Column(Float)  # 当前费率
    min_subscription_amount = Column(String(50))  # 最低申购金额
    is_hb = Column(String(10))  # 是否货币基金
    return_1y = Column(Float)  # 近1年收益率（用于排序）
    basic_json = Column(Text)  # 完整基本信息JSON
    performance_json = Column(Text)  # 业绩数据JSON (收益率)
    created_time = Column(DateTime, default=datetime.now)
    updated_time = Column(DateTime, default=datetime.now, onupdate=datetime.now)


class FundTrend(Base):
    """
    基金走势数据表
    数据来源: pingzhongdata.js API
    """

    __tablename__ = 'fund_trend'

    id = Column(Integer, primary_key=True, autoincrement=True)
    fund_code = Column(String(6), unique=True, nullable=False, index=True)
    net_worth_trend_json = Column(Text)  # 单位净值走势
    accumulated_net_worth_json = Column(Text)  # 累计净值走势
    position_trend_json = Column(Text)  # 仓位变动趋势
    total_return_trend_json = Column(Text)  # 总收益率走势
    ranking_trend_json = Column(Text)  # 同类排名走势
    ranking_percentage_json = Column(Text)  # 排名百分位走势
    scale_fluctuation_json = Column(Text)  # 规模变动数据
    updated_time = Column(DateTime, default=datetime.now, onupdate=datetime.now)


class FundEstimate(Base):
    """
    基金实时估值表
    数据来源: fundgz.js API
    """

    __tablename__ = 'fund_estimate'

    id = Column(Integer, primary_key=True, autoincrement=True)
    fund_code = Column(String(6), unique=True, nullable=False, index=True)
    name = Column(String(100))
    net_worth = Column(String(50))  # 最新净值
    net_worth_date = Column(String(50))  # 净值日期
    estimate_value = Column(String(50))  # 估算净值
    estimate_change = Column(String(50))  # 估算涨跌幅
    estimate_time = Column(String(50))  # 估算时间
    updated_time = Column(DateTime, default=datetime.now, onupdate=datetime.now)


class FundPortfolio(Base):
    """
    基金持仓表
    数据来源: pingzhongdata.js API
    """

    __tablename__ = 'fund_portfolio'

    id = Column(Integer, primary_key=True, autoincrement=True)
    fund_code = Column(String(6), unique=True, nullable=False, index=True)
    stock_codes_json = Column(Text)  # 股票持仓
    bond_codes_json = Column(Text)  # 债券持仓
    stock_codes_new_json = Column(Text)  # 最新股票持仓
    bond_codes_new_json = Column(Text)  # 最新债券持仓
    updated_time = Column(DateTime, default=datetime.now, onupdate=datetime.now)


class FundExtraData(Base):
    """
    基金扩展数据表
    数据来源: pingzhongdata.js API
    """

    __tablename__ = 'fund_extra_data'

    id = Column(Integer, primary_key=True, autoincrement=True)
    fund_code = Column(String(6), unique=True, nullable=False, index=True)
    holder_structure_json = Column(Text)  # 持有人结构
    asset_allocation_json = Column(Text)  # 资产配置
    performance_evaluation_json = Column(Text)  # 业绩评价
    fund_managers_json = Column(Text)  # 基金经理信息
    subscription_redemption_json = Column(Text)  # 申购赎回状态
    same_type_funds_json = Column(Text)  # 同类型基金
    updated_time = Column(DateTime, default=datetime.now, onupdate=datetime.now)


class FundNavHistory(Base):
    """One row per fund and trade date, following ifund's local NAV cache model."""

    __tablename__ = 'fund_nav_history'
    __table_args__ = (UniqueConstraint('fund_code', 'trade_date', name='uq_fund_nav_history_code_date'),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    fund_code = Column(String(6), nullable=False, index=True)
    trade_date = Column(String(10), nullable=False, index=True)
    nav = Column(Float)
    acc_nav = Column(Float)
    daily_return = Column(Float)
    fetch_time = Column(DateTime, default=datetime.now)
    updated_time = Column(DateTime, default=datetime.now, onupdate=datetime.now)


class FundDetailSnapshot(Base):
    """Short-lived, immutable detail used by the dashboard and backtests."""

    __tablename__ = 'fund_detail_snapshot'

    id = Column(String(32), primary_key=True)
    fund_code = Column(String(32), nullable=False)
    created_at = Column(DateTime, nullable=False, index=True)
    payload = Column(LargeBinary, nullable=False)


class FundDisclosure(Base):
    """One public holdings report per fund, period and publishing source."""

    __tablename__ = 'fund_disclosure'
    fund_code = Column(String(6), primary_key=True)
    report_date = Column(String(10), primary_key=True)
    source = Column(String(32), primary_key=True)
    captured_at = Column(DateTime, nullable=False)
    payload = Column(Text, nullable=False)
