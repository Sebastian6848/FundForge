"""Coalesce concurrent requests for the same dashboard feed."""

import logging
from threading import Lock
from weakref import WeakValueDictionary

from .queries import QueryCache

_cache = QueryCache()
_last = QueryCache()
_locks = WeakValueDictionary()
_guard = Lock()


def _lock(key):
    # Callers hold a strong reference while waiting or fetching.
    with _guard:
        return _locks.setdefault(key, Lock())


def read(key, fetch, ttl=60):
    with _lock(key):
        current = _cache.get(key)
        if current:
            return current
        try:
            value = fetch()
        except Exception as exc:  # noqa: BLE001 - isolate independent upstream failures
            logging.getLogger(__name__).warning("Dashboard %s failed (%s)", key, type(exc).__name__)
            value = None
        if value:
            result = value, False
            _cache.put(key, result, ttl)
            _last.put(key, value, 86400)
            return result
        result = _last.get(key), True
        _cache.put(key, result, 20)
        return result
