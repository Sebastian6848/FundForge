import json
import threading
import time

from fundforge.core.settings import STOCK_LIST_CACHE
from fundforge.data.providers.biying.api import stocks as biying
from fundforge.data.providers.mairui.api import stocks as mairui


class StockService:
    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super(StockService, cls).__new__(cls)
                    cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self.stock_details = {}  # Map code -> {name, market}
        self.last_update = 0
        self.cache_ttl = 24 * 3600 * 10  # 10 days
        self.cache_file = STOCK_LIST_CACHE
        self._load_data()
        self._initialized = True

    def _load_data(self):
        """Load stock data from local cache; refresh if missing or expired."""
        loaded = self._load_from_cache()

        if not loaded or self._is_cache_expired():
            threading.Thread(target=self._refresh_cache, daemon=True).start()

    def _load_from_cache(self):
        if not self.cache_file.exists():
            return False

        try:
            with open(self.cache_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.last_update = data.get("last_update", 0)
            self.stock_details = data.get("stock_details", {})
            return bool(self.stock_details)
        except Exception as e:
            print(f"Error loading stock cache: {e}")
            return False

    def _is_cache_expired(self):
        if not self.last_update:
            return True
        return (time.time() - self.last_update) > self.cache_ttl

    def _save_to_cache(self):
        try:
            self.cache_file.parent.mkdir(parents=True, exist_ok=True)
            with open(self.cache_file, "w", encoding="utf-8") as f:
                json.dump(
                    {"last_update": self.last_update, "stock_details": self.stock_details},
                    f,
                    ensure_ascii=False,
                )
        except Exception as e:
            print(f"Error saving stock cache: {e}")

    def _refresh_cache(self):
        """Download stock list and save to local cache."""
        self._fetch_all()
        self._save_to_cache()

    def _fetch_all(self):
        self.stock_details.update(biying.fetch())
        self.stock_details.update(mairui.fetch())
        self.last_update = time.time()
        print(f"Stock data loaded. Total: {len(self.stock_details)}")

    @staticmethod
    def references(codes):
        from fundforge.data.providers.data_bridge.api import stock_references

        return stock_references(codes)

    def normalize_code(self, internal_code):
        """
        Normalize internal EastMoney code to standard stock code.
        - HK: 6990116 -> 06990
        - A: 0025580 -> 002558, 6034861 -> 603486
        - US/foreign (contains letters): return as-is, no mangling
        """
        if not internal_code:
            return ""

        str_code = str(internal_code).strip()

        # Non-numeric codes → US/foreign stock, return as-is
        if not str_code.isdigit():
            return str_code

        # Check if HK stock
        if str_code.endswith("116") and len(str_code) > 3:
            raw_code = str_code[:-3]
            return raw_code.zfill(5)

        # A-Share (remove last digit suffix)
        if len(str_code) > 1:
            raw_code = str_code[:-1]
        else:
            raw_code = str_code

        return raw_code.zfill(6)

    def get_stock_info(self, internal_code):
        """
        Convert internal code to full info {name, market}.
        """
        search_code = self.normalize_code(internal_code)

        if search_code in self.stock_details:
            return self.stock_details[search_code]

        return {"name": search_code, "market": "--"}
