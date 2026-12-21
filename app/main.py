from contextlib import asynccontextmanager
import os

from fastapi import FastAPI, Header, Request, Response, status
from fastapi.responses import JSONResponse
import redis.asyncio as aioredis

from app.limiter import TokenBucketLimiter

CAPACITY = float(os.getenv("RATE_LIMIT_CAPACITY", "5"))
REFILL_RATE = float(os.getenv("RATE_LIMIT_REFILL_RATE", "1.0"))
REDIS_URL = os.getenv("REDIS_URL", "redis://127.0.0.1:6379/0")


@asynccontextmanager
async def lifespan(app: FastAPI):
    client = aioredis.from_url(REDIS_URL, decode_responses=True)
    app.state.redis = client
    try:
        yield
    finally:
        await client.aclose()


app = FastAPI(title="Distributed Rate Limiter", lifespan=lifespan)
limiter = TokenBucketLimiter(capacity=CAPACITY, refill_rate=REFILL_RATE)


@app.get("/health/redis")
async def redis_health(request: Request):
    pong = await request.app.state.redis.ping()
    return {"redis_ping": pong}


@app.get("/work")
def do_work(
    request: Request,
    response: Response,
    x_api_key: str | None = Header(default=None),
):
    client_key = x_api_key or (request.client.host if request.client else "anonymous")
    allowed, remaining, retry_after = limiter.allow(client_key)

    response.headers["X-RateLimit-Remaining"] = str(remaining)
    if not allowed:
        retry_seconds = max(1, int(retry_after + 0.999))
        return JSONResponse(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            content={"detail": "Rate limit exceeded", "retry_after_seconds": retry_after},
            headers={
                "Retry-After": str(retry_seconds),
                "X-RateLimit-Remaining": str(remaining),
            },
        )

    return {"status": "ok", "remaining": remaining}