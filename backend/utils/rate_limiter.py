import time
from collections import defaultdict, deque
from threading import Lock


class RateLimitExceeded(Exception):
    pass


class InMemoryRateLimiter:
    def __init__(self, per_minute: int, per_day: int):
        self.per_minute = per_minute
        self.per_day = per_day
        self._minute_events: dict[str, deque[float]] = defaultdict(deque)
        self._day_events: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def check(self, client_key: str) -> None:
        now = time.monotonic()
        with self._lock:
            minute = self._minute_events[client_key]
            day = self._day_events[client_key]
            while minute and now - minute[0] >= 60:
                minute.popleft()
            while day and now - day[0] >= 86400:
                day.popleft()
            if len(minute) >= self.per_minute:
                raise RateLimitExceeded("Too many AI requests. Please try again later.")
            if len(day) >= self.per_day:
                raise RateLimitExceeded("Daily AI request limit exceeded.")
            minute.append(now)
            day.append(now)