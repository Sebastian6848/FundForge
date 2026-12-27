import logging
import time

from fundforge.infrastructure.http import request
from fundforge.infrastructure.http.errors import ConnectionError as MDConnectionError
from fundforge.infrastructure.http.errors import ParseError

logger = logging.getLogger(__name__)


class EastMoneyCircuitBreaker:
    """East Money API 熔断器（模块级单例）"""

    def __init__(self):
        import threading

        self._lock = threading.Lock()
        self._consecutive_failures = 0
        self._state = "closed"  # closed | open | half_open
        self._open_time: float = 0.0
        self.FAILURE_THRESHOLD = 3  # 连续失败 3 次触发熔断
        self.RECOVERY_TIMEOUT = 300  # 5 分钟后尝试恢复

    def is_open(self) -> bool:
        """检查熔断器是否打开（应跳过 East Money 调用）"""
        with self._lock:
            if self._state == "closed":
                return False
            if self._state == "open":
                if time.time() - self._open_time >= self.RECOVERY_TIMEOUT:
                    self._state = "half_open"
                    logger.info("[CircuitBreaker] East Money 熔断器进入半开状态，尝试恢复")
                    return False
                return True
            # half_open: 放行一次探测请求
            return False

    def record_success(self):
        """记录成功，闭合熔断器"""
        with self._lock:
            was_open = self._state != "closed"
            self._consecutive_failures = 0
            self._state = "closed"
            if was_open:
                logger.info("[CircuitBreaker] East Money 熔断器已闭合，恢复正常")

    def record_failure(self):
        """记录失败"""
        with self._lock:
            self._consecutive_failures += 1
            if self._consecutive_failures >= self.FAILURE_THRESHOLD and self._state != "open":
                self._state = "open"
                self._open_time = time.time()
                logger.warning(
                    "[CircuitBreaker] East Money 熔断器打开 "
                    f"（连续 {self._consecutive_failures} 次失败），"
                    f"将在 {self.RECOVERY_TIMEOUT}s 后重试"
                )


_breaker = EastMoneyCircuitBreaker()


def get_json(url, **kwargs):
    if _breaker.is_open():
        raise MDConnectionError("East Money 熔断器已打开，跳过请求", source="circuit_breaker")
    try:
        result = request.get_json(url, **kwargs)
    except ParseError:
        _breaker.record_success()
        raise
    except Exception:
        _breaker.record_failure()
        raise
    _breaker.record_success()
    return result
