from dataclasses import dataclass
import threading
import time


@dataclass
class _Bucket:
    tokens: float
    last_refill: float


class TokenBucketLimiter:
    def __init__(self, capacity: float, refill_rate: float) -> None:
        if capacity <= 0 or refill_rate <= 0:
            raise ValueError("capacity and refill_rate must be positive")
        self.capacity = float(capacity)
        self.refill_rate = float(refill_rate)
        self._lock = threading.Lock()
        self._buckets: dict[str, _Bucket] = {}

    def allow(self, key: str, cost: float = 1.0, now: float | None = None) -> tuple[bool, int, float]:
        if cost <= 0:
            raise ValueError("cost must be positive")
        current = time.monotonic() if now is None else now

        with self._lock:
            bucket = self._buckets.get(key)
            if bucket is None:
                bucket = _Bucket(tokens=self.capacity, last_refill=current)
                self._buckets[key] = bucket
            else:
                elapsed = max(0.0, current - bucket.last_refill)
                bucket.tokens = min(self.capacity, bucket.tokens + elapsed * self.refill_rate)
                bucket.last_refill = current

            if bucket.tokens >= cost:
                bucket.tokens -= cost
                return True, int(bucket.tokens), 0.0

            retry_after = (cost - bucket.tokens) / self.refill_rate
            return False, int(bucket.tokens), retry_after