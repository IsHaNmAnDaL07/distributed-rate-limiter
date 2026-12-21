import time
import redis

TOKEN_BUCKET_LUA = """
local key = KEYS[1]
local capacity = tonumber(ARGV[1])
local refill_rate = tonumber(ARGV[2])
local now = tonumber(ARGV[3])
local cost = tonumber(ARGV[4])

local data = redis.call("HMGET", key, "tokens", "last_refill")
local tokens = tonumber(data[1])
local last_refill = tonumber(data[2])

if tokens == nil then
  tokens = capacity
  last_refill = now
else
  local elapsed = math.max(0, now - last_refill)
  tokens = math.min(capacity, tokens + elapsed * refill_rate)
  last_refill = now
end

local allowed = 0
local retry_after = 0.0

if tokens >= cost then
  tokens = tokens - cost
  allowed = 1
else
  retry_after = (cost - tokens) / refill_rate
end

redis.call("HMSET", key, "tokens", tokens, "last_refill", last_refill)
redis.call("EXPIRE", key, math.max(60, math.ceil(capacity / refill_rate) * 2))

return {allowed, math.floor(tokens), tostring(retry_after)}
"""


class RedisTokenBucketLimiter:
    def __init__(
        self,
        redis_url: str,
        capacity: float,
        refill_rate: float,
        fail_open: bool = True,
    ) -> None:
        self.client = redis.Redis.from_url(redis_url, decode_responses=True)
        self.capacity = float(capacity)
        self.refill_rate = float(refill_rate)
        self.fail_open = fail_open
        self._script = self.client.register_script(TOKEN_BUCKET_LUA)

    def allow(self, key: str, cost: float = 1.0) -> tuple[bool, int, float]:
        now = time.time()
        try:
            allowed, remaining, retry_after = self._script(
                keys=[f"rl:{key}"],
                args=[self.capacity, self.refill_rate, now, cost],
            )
            return bool(int(allowed)), int(remaining), float(retry_after)
        except redis.RedisError:
            if self.fail_open:
                return True, int(self.capacity), 0.0
            return False, 0, 1.0