from __future__ import annotations

from typing import Dict, List, Optional

from fundforge.core.nav import NavPoint


def _moving_averages(points: List[NavPoint], windows: List[int]) -> Dict[int, List[Optional[float]]]:
    result: Dict[int, List[Optional[float]]] = {}
    navs = [p.nav for p in points]
    for window in windows:
        values: List[Optional[float]] = []
        for idx in range(len(navs)):
            if idx + 1 < window:
                values.append(None)
            else:
                chunk = navs[idx + 1 - window : idx + 1]
                values.append(sum(chunk) / window)
        result[window] = values
    return result
