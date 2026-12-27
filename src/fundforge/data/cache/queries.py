from copy import deepcopy
from threading import Lock
from time import monotonic


class QueryCache:
    """Bound successful results and isolate callers from mutable cached values."""

    def __init__(self):
        self._cache = {}
        self._lock = Lock()

    def get(self, key, *, allow_stale=False):
        with self._lock:
            expires, result = self._cache.get(key, (0, None))
            if allow_stale or expires > monotonic():
                return deepcopy(result)

    def put(self, key, result, ttl):
        with self._lock:
            if len(self._cache) >= 128 and key not in self._cache:
                self._cache.pop(next(iter(self._cache)))
            self._cache[key] = (monotonic() + ttl, deepcopy(result))
