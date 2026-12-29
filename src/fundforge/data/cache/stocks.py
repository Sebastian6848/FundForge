import json
import logging
import threading
import time

from fundforge.core.settings import STOCK_LIST_CACHE
from fundforge.infrastructure.cache.files import write_json


class StockCache:
    def __init__(self, fetch):
        self.fetch = fetch
        self.stock_details = {}  # Map code -> {name, market}
        self.last_update = 0
        self.cache_ttl = 24 * 3600 * 10  # 10 days
        self.cache_file = STOCK_LIST_CACHE
        self._load_data()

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
            logging.getLogger(__name__).warning("Error loading stock cache: %s", e)
            return False

    def _is_cache_expired(self):
        if not self.last_update:
            return True
        return (time.time() - self.last_update) > self.cache_ttl

    def _save_to_cache(self):
        try:
            write_json(self.cache_file, {"last_update": self.last_update, "stock_details": self.stock_details})
        except Exception as e:
            logging.getLogger(__name__).warning("Error saving stock cache: %s", e)

    def _refresh_cache(self):
        """Download stock list and save to local cache."""
        self._fetch_all()
        self._save_to_cache()

    def _fetch_all(self):
        fresh = self.fetch()
        if fresh:
            self.stock_details = {**self.stock_details, **fresh}
            self.last_update = time.time()
