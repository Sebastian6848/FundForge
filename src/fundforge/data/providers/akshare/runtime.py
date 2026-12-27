"""Serialize AKShare functions that initialize the same native MiniRacer runtime.

Concurrent first use from different providers can abort the entire Python process.
"""

from threading import Lock

_js_lock = Lock()


def run_js_provider(fetch, **params):
    with _js_lock:
        return fetch(**params)
