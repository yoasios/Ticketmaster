# Tests

The entire test suite is consolidated into a single file:

```
test_complete_system.py
```

## Running

```bash
python -m pytest tests/test_complete_system.py -v
```

## How it works

- The real FastAPI app is exercised in-process via `httpx.ASGITransport`
  (no external server needed).
- A dedicated SQLite database (`tests/.test_complete_system.db`) is created
  fresh on every run; the development database is never touched.
- Redis is replaced by `fakeredis` (injected into the app's cache singleton),
  so no Redis server is needed. Tests that verify Redis-outage behaviour
  toggle `cache.enabled` explicitly.
- Each simulated user gets a unique `X-Forwarded-For` IP because the app's
  rate limiter buckets per client IP.

## Coverage

Authentication/JWT/cookies, venue CRUD + validation + search, venue booking
lifecycle (pricing, 6-day gap, cancellation, slot reactivation), seat booking
(sections, attendee limits, replacement, cancellation), Redis locks
(TTLs, stale-lock recovery, outage fail-closed), DB integrity, concurrency
race conditions, security/IDOR/injection/rate-limiting, input validation and
boundary values, WebSocket ping/pong, and performance smoke tests.

Tests marked `xfail` document confirmed application defects (see docstrings
and the final audit report): pydantic v2 validator bypass on omitted fields,
timezone-aware datetime crash, venue-update wiping booking locks, and a
stale-lock recovery race under concurrency.
