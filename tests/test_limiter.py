from concurrent.futures import ThreadPoolExecutor

from app.limiter import TokenBucketLimiter


def test_burst_block_and_refill():
    limiter = TokenBucketLimiter(capacity=3, refill_rate=1.0)
    t0 = 100.0

    assert limiter.allow("client-a", now=t0)[0] is True
    assert limiter.allow("client-a", now=t0)[0] is True
    assert limiter.allow("client-a", now=t0)[0] is True

    allowed, remaining, retry_after = limiter.allow("client-a", now=t0)
    assert allowed is False
    assert remaining == 0
    assert retry_after == 1.0

    assert limiter.allow("client-a", now=t0 + 2.0)[0] is True


def test_concurrent_threads_respect_capacity():
    limiter = TokenBucketLimiter(capacity=5, refill_rate=0.001)
    t0 = 200.0

    with ThreadPoolExecutor(max_workers=12) as pool:
        results = list(pool.map(lambda _: limiter.allow("shared", now=t0)[0], range(30)))

    assert sum(results) == 5