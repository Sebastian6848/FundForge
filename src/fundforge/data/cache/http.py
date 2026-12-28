"""Public fund endpoints. Only decode data, never execute downloaded JavaScript."""

from collections import OrderedDict
from threading import Lock
from time import monotonic
from urllib.parse import urlsplit

import requests

_cache = OrderedDict()
_failures = {}
_lock = Lock()
_slots = [Lock() for _ in range(32)]


def get(url, *, ttl=300, referer=None):
    """Bounded cache of immutable responses and a short cooldown on transport outages."""
    host = urlsplit(url).hostname
    with _slots[hash(url) % len(_slots)]:
        now = monotonic()
        with _lock:
            expiry, body = _cache.get(url, (0, None))
            if ttl > 0 and expiry > now:
                return body
            failures, retry = _failures.get(host, (0, 0))
            if now < retry:
                raise ConnectionError("upstream cooling down")
        try:
            response = requests.get(
                url,
                headers={"User-Agent": "Mozilla/5.0", "Referer": referer or "https://" + host + "/"},
                timeout=(2, 5),
            )
            response.raise_for_status()
            body = response.content.decode("utf-8-sig")
        except requests.RequestException as exc:
            if (
                exc.response is None
                or exc.response.status_code in (403, 429)
                or exc.response.status_code >= 500
            ):
                with _lock:
                    count = _failures.get(host, (0, 0))[0] + 1
                    _failures[host] = (count, monotonic() + 60 if count >= 3 else 0)
            raise
        with _lock:
            _failures.pop(host, None)
            if ttl > 0 and body and len(body) <= 2_000_000:
                _cache[url] = (monotonic() + ttl, body)
                _cache.move_to_end(url)
                if len(_cache) > 96:
                    _cache.popitem(last=False)
        return body
