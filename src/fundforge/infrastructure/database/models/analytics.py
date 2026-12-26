from datetime import datetime

from sqlalchemy import Column, DateTime, Float, Integer, String

from .base import Base


class FundRiskMetrics(Base):
    """
    基金风险指标表
    数据来源: 根据 FundTrend.net_worth_trend 计算
    """

    __tablename__ = 'fund_risk_metrics'

    id = Column(Integer, primary_key=True, autoincrement=True)
    fund_code = Column(String(6), unique=True, nullable=False, index=True)

    # 最大回撤（百分比）
    max_drawdown_3m = Column(Float)  # 近3月
    max_drawdown_6m = Column(Float)  # 近6月
    max_drawdown_1y = Column(Float)  # 近1年
    max_drawdown_3y = Column(Float)  # 近3年
    max_drawdown_all = Column(Float)  # 成立以来

    # 夏普比率
    sharpe_ratio_1y = Column(Float)  # 近1年
    sharpe_ratio_3y = Column(Float)  # 近3年

    # 年化波动率（百分比）
    volatility_1y = Column(Float)  # 近1年
    volatility_3y = Column(Float)  # 近3年

    # 年化收益率（百分比）
    annual_return_1y = Column(Float)  # 近1年
    annual_return_3y = Column(Float)  # 近3年

    # 卡玛比率
    calmar_ratio_1y = Column(Float)  # 近1年
    calmar_ratio_3y = Column(Float)  # 近3年

    updated_time = Column(DateTime, default=datetime.now, onupdate=datetime.now)


class FundScreeningRank(Base):
    """
    基金筛选排名表
    只存储筛选功能特有的数据：同类排名百分位、4433标记
    其他数据通过 JOIN 查询 FundBasicInfo、FundRiskMetrics
    """

    __tablename__ = 'fund_screening_rank'

    id = Column(Integer, primary_key=True, autoincrement=True)
    fund_code = Column(String(6), unique=True, nullable=False, index=True)

    # 同类排名百分位（值越小越好，前10%=10）
    rank_pct_1m = Column(Float)  # 近1月
    rank_pct_3m = Column(Float)  # 近3月
    rank_pct_6m = Column(Float)  # 近6月
    rank_pct_1y = Column(Float)  # 近1年
    rank_pct_2y = Column(Float)  # 近2年
    rank_pct_3y = Column(Float)  # 近3年

    # 筛选标记
    pass_4433 = Column(Integer, default=0)  # 是否通过4433法则

    updated_time = Column(DateTime, default=datetime.now, onupdate=datetime.now)
