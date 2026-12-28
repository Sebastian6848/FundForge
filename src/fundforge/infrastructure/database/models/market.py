from datetime import datetime

from sqlalchemy import Column, DateTime, Float, Integer, String, Text

from .base import Base


class StockIndustry(Base):
    """Local cache for stock industry labels used by fund holding analysis."""

    __tablename__ = 'stock_industry'

    id = Column(Integer, primary_key=True, autoincrement=True)
    stock_code = Column(String(6), unique=True, nullable=False, index=True)
    stock_name = Column(String(100))
    industry = Column(String(100), index=True)
    region = Column(String(100))
    concepts_json = Column(Text)
    source = Column(String(50), default='data_service')
    updated_time = Column(DateTime, default=datetime.now, onupdate=datetime.now)


class FundIndustryTag(Base):
    """Persisted fund industry classification inferred from top stock holdings."""

    __tablename__ = 'fund_industry_tag'

    id = Column(Integer, primary_key=True, autoincrement=True)
    fund_code = Column(String(6), unique=True, nullable=False, index=True)
    industry_tag = Column(String(100), nullable=False, index=True)
    industry_count = Column(Integer, default=0)
    industry_ratio = Column(Float, default=0.0)
    basis = Column(String(30))
    source = Column(String(50), default='top_stock_holdings')
    detail_json = Column(Text)
    unresolved_count = Column(Integer, default=0)
    updated_time = Column(DateTime, default=datetime.now, onupdate=datetime.now)
