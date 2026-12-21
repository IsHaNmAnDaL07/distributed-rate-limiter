# Distributed Rate Limiter

A Python and FastAPI rate limiter implementing the **Token Bucket** algorithm. Built in stages to move from a thread-safe in-memory implementation to a Redis-backed distributed service.

## Features (Stage 1 — In-Memory)
- **Token Bucket algorithm** (`app/limiter.py`) with configurable `capacity` and `refill_rate`.
- **Thread-safe** updates using `threading.Lock` and `time.monotonic()` to avoid race conditions and clock jumps.
- **FastAPI endpoint** (`app/main.py`) at `GET /work` that identifies clients by `X-API-Key` (falling back to IP address), sets `X-RateLimit-Remaining`, and returns `429 Too Many Requests` with a `Retry-After` header when limited.
- **Automated tests** (`tests/test_limiter.py`) covering burst limiting, refill behavior, and concurrent thread access using `pytest`.

## Project Structure
```text
distributed-rate-limiter/
├── app/
│   ├── __init__.py
│   ├── limiter.py
│   └── main.py
├── tests/
│   └── test_limiter.py
├── .gitignore
└── README.md