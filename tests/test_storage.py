import os
import subprocess
import sys


def test_clean_start_and_cache_round_trip(tmp_path):
    env = {**os.environ, "FUNDFORGE_HOME": str(tmp_path)}
    env.pop("FUNDFORGE_DATABASE_URL", None)
    # Set the home before importing settings or constructing the SQLAlchemy engine.
    subprocess.run(
        [
            sys.executable,
            "-c",
            """
from unittest.mock import patch
from fundforge.infrastructure.database.session import init_db
from fundforge.infrastructure.cache.fund_list import FundListCache
from fundforge.data.providers.eastmoney.fund.funds import FundAPI
from fundforge.data.cache.stocks import StockCache
from fundforge.data.markets.sectors import MarketDataService

init_db()
with patch.object(FundListCache, '_auto_refresh_if_stale'):
    funds = FundListCache()
    funds.fund_list = [{'CODE': '000001', 'TYPE': '混合型'}]
    funds._save_cache()
    assert FundListCache().fund_list == funds.fund_list
    assert FundAPI()._load_fund_type_cache()['000001'] == '混合型'

with patch.object(StockCache, '_load_data'):
    stocks = StockCache(dict)
    stocks.stock_details = {'000001': {'name': '示例'}}
    stocks._save_to_cache()
    stocks.stock_details = {}
    assert stocks._load_from_cache()
    assert stocks.stock_details['000001']['name'] == '示例'

market = MarketDataService()
market._save_sector_cache({'data': [{'name': '板块'}]})
assert market._load_sector_cache(1)['data'][0]['name'] == '板块'
""",
        ],
        env=env,
        check=True,
    )
    storage = tmp_path / "storage"
    assert (storage / "database/funds.db").is_file()
    assert (storage / "backups").is_dir()
    assert {p.name for p in (storage / "cache").iterdir()} == {
        "fund_list.json",
        "stock_list.json",
        "sector_rank.json",
    }
    assert not (tmp_path / "data").exists()


def test_failed_cache_write_preserves_previous_file(tmp_path):
    import pytest

    from fundforge.infrastructure.cache.files import write_json

    path = tmp_path / "cache.json"
    write_json(path, [1])
    with pytest.raises(TypeError):
        write_json(path, [object()])
    assert path.read_text() == "[1]"
    assert list(tmp_path.iterdir()) == [path]
