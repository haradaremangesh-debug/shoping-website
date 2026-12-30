import pytest

from backend.utils.rate_limiter import InMemoryRateLimiter, RateLimitExceeded


def test_minute_limit():
    limiter = InMemoryRateLimiter(per_minute=2, per_day=100)
    limiter.check("test-client")
    limiter.check("test-client")
    with pytest.raises(RateLimitExceeded):
        limiter.check("test-client")


def test_separate_clients():
    limiter = InMemoryRateLimiter(per_minute=1, per_day=100)
    limiter.check("client-a")
    limiter.check("client-b")