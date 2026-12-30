"""Limit how many requests we accept per minute."""

import threading
import time


class RateLimit:
    """Count requests per key (a visitor, a site...) and start again every minute.

    The counts live in memory: enough while the server is a single copy.
    """

    def __init__(self, per_minute: int) -> None:
        self.per_minute = per_minute
        self._minute = 0
        self._counts: dict[str, int] = {}
        self._lock = threading.Lock()  # FastAPI answers several requests at the same time

    def allow(self, key: str) -> bool:
        """Count one request. False if this key has used all of its minute."""
        with self._lock:
            minute = int(time.time() // 60)
            if minute != self._minute:
                self._minute, self._counts = minute, {}
            self._counts[key] = self._counts.get(key, 0) + 1
            return self._counts[key] <= self.per_minute
