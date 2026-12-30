from datetime import datetime

from sqlalchemy import JSON, Column, DateTime, Integer, String

from .base import Base


class FundWatchlistGroup(Base):
    """自选分组表"""

    __tablename__ = 'fund_watchlist_group'

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(50), nullable=False)
    sort_order = Column(Integer, default=0)
    created_time = Column(DateTime, default=datetime.now)
    updated_time = Column(DateTime, default=datetime.now, onupdate=datetime.now)


class FundWatchlist(Base):
    """基金自选表"""

    __tablename__ = 'fund_watchlist'

    id = Column(Integer, primary_key=True, autoincrement=True)
    fund_code = Column(String(6), unique=True, nullable=False, index=True)
    fund_name = Column(String(100), nullable=False)
    fund_type = Column(String(50))
    group_id = Column(Integer, default=None)
    sort_order = Column(Integer, default=0)
    created_time = Column(DateTime, default=datetime.now)
    updated_time = Column(DateTime, default=datetime.now, onupdate=datetime.now)


class AssetLedger(Base):
    __tablename__ = "asset_ledger"

    id = Column(Integer, primary_key=True)
    name = Column(String(40), nullable=False, unique=True)
    revision = Column(Integer, nullable=False)
    positions = Column(JSON, nullable=False)


class LedgerEntry(Base):
    """Client identifiers are scoped to one book, including cancelled orders."""

    __tablename__ = "ledger_entry"

    ledger_id = Column(Integer, primary_key=True)
    entry_id = Column(String(128), primary_key=True)
    payload = Column(JSON, nullable=False)


class LedgerValuation(Base):
    """Latest reproducible account series for a book revision."""

    __tablename__ = "ledger_valuation"

    ledger_id = Column(Integer, primary_key=True)
    revision = Column(Integer, nullable=False)
    report = Column(JSON, nullable=False)
