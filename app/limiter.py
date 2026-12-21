import time
import redis.asyncio as aioredis

TOKEN_BUCKET_LUA = """
local key = KEYS[1]
local capacity = tonumber(ARGV[1])
local refill_rate = tonumber(ARGV[2])
local now = tonumber(ARGV[3])
local requested = tonumber(ARGV[4])

local data = redis.call("HMGET", key, "tokens", "last")
local tokens = tonumber(data[1])
local last = tonumber(data[2])

if tokens == nil then
  tokens = capacity
  last = now
else
  local elapsed = math.max(0, now - last)
  tokens = math.min(capacity, tokens + elapsed * refill_rate)
  last = now
end

local allowed = 0
local retry_after = 0.0

if tokens >= requested then
  tokens = tokens - requested
  allowed = 1
else
  if refill_rate > 0 then
    retry_after = (requested - tokens) / refill_rate
  else
    retry_after = 1.0
  end
end

redis.call("HMSET", key, "tokens", tokens, "last", last)
local ttl = math.ceil(math.max(1, capacity / math.max(refill_rate, 0.1)) * 2)
redis.call("EXPIRE", key, ttl)

return {allowed, math.floor(tokens), tostring(retry_after)}
"""


class RedisTokenBucketLimiter:
    def __init__(self, redis_client: aioredis.Redis, capacity: float, refill_rate: float):
        self.redis = redis_client
        self.capacity = capacity
        self.refill_rate = refill_rate
        self._script = self.redis.register_script(TOKEN_BUCKET_LUA)

    async def allow(self, key: str, requested: float = 1.0):
        redis_key = f"rl:bucket:{key}"
        now = time.time()
        allowed, remaining, retry_after = await self._script(
            keys=[redis_key],
            args=[self.capacity, self.refill_rate, now, requested],
        )
        return bool(allowed), int(remaining), float(retry_after)