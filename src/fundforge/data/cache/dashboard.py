"""Coalesce concurrent requests for the same dashboard feed."""

import logging
from functools import lru_cache
from threading import Lock

from .queries import QueryCache

_cache = QueryCache()


@lru_cache(maxsize=80)
def _lock(key):
    return Lock()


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
            _cache.put(("last", key), value, 86400)
            return result
        result = _cache.get(("last", key)), True
        _cache.put(key, result, 20)
        return result
