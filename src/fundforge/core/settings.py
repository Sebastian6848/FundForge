"""Shared paths for the API, worker, SDK and data providers."""

import os
from pathlib import Path

from dotenv import load_dotenv

_ROOT = Path(__file__).resolve().parents[3]
_DEFAULT = _ROOT if (_ROOT / "pyproject.toml").is_file() else Path.home() / ".fundforge"
HOME = Path(os.environ.get("FUNDFORGE_HOME", _DEFAULT)).expanduser().resolve()
load_dotenv(HOME / ".env")

STORAGE_DIR = HOME / "storage"
DATABASE_PATH = STORAGE_DIR / "database" / "funds.db"
CACHE_DIR = STORAGE_DIR / "cache"
BACKUP_DIR = STORAGE_DIR / "backups"
FUND_LIST_CACHE = CACHE_DIR / "fund_list.json"
STOCK_LIST_CACHE = CACHE_DIR / "stock_list.json"
SECTOR_RANK_CACHE = CACHE_DIR / "sector_rank.json"
STATIC_DIR = HOME / "apps/web/dist"


def ensure_storage():
    for directory in (DATABASE_PATH.parent, CACHE_DIR, BACKUP_DIR):
        directory.mkdir(parents=True, exist_ok=True)
