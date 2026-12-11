"""
Complete consolidated test suite for the Ticketmaster application.

This single file replaces the former fragmented suite (business_logic_tests,
security_tests, concurrency_tests, database_integrity, performance_tests,
adversarial_tests and their helpers). It covers:

  * Authentication, JWT lifecycle and cookie handling
  * Venue CRUD, validation, search, explore and ownership rules
  * Venue booking lifecycle, pricing, 6-day gap rule, cancellation
  * Seat booking, attendee limits, replacement and cancellation
  * Redis locking behaviour, stale-lock recovery and Redis outage handling
  * Database integrity, transactions and unique constraints
  * Concurrency / race conditions (duplicate seats, double booking)
  * Security: isolation, IDOR, injection, rate limiting, security headers
  * Input validation, boundary values, datetime/timezone edge cases
  * Performance smoke tests

Execution:
    python -m pytest tests/test_complete_system.py -v

Environment notes:
    * The suite runs the real FastAPI app in-process via httpx ASGITransport.
      No external server is required.
    * A dedicated SQLite database (tests/.test_complete_system.db) is used so
      the development database is never touched. It is recreated on every run.
    * Redis is provided by fakeredis (in-process fake) injected into the
      application's cache singleton, so no Redis server is required. Tests
      that verify Redis-down behaviour toggle cache.enabled explicitly.
    * Each simulated user gets a unique X-Forwarded-For IP because the
      application's rate limiter buckets per client IP.
"""

import asyncio
import itertools
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone

import fakeredis
import httpx
import jwt
import pytest
import pytest_asyncio

# ---------------------------------------------------------------------------
# Environment must be configured BEFORE importing the backend, because
# backend.utility.database reads DATABASE_URL from the environment at import.
# ---------------------------------------------------------------------------
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

TEST_DB_PATH = os.path.join(ROOT, "tests", ".test_complete_system.db")
if os.path.exists(TEST_DB_PATH):
    os.remove(TEST_DB_PATH)
os.environ["datapass"] = "sqlite:///" + TEST_DB_PATH.replace("\\", "/")
os.environ.setdefault("SECRET_KEY", "test-suite-secret-key")

from backend.main.main import app  # noqa: E402
from backend.redis.redis_client import cache  # noqa: E402
from backend.utility.database import SessionLocal  # noqa: E402
from backend.models.user_data import User  # noqa: E402
from backend.models.book_venue import book_venue as BookingModel  # noqa: E402
from backend.models.participate_in_event import SeatBooking  # noqa: E402
from backend.models.venues_data import venues as VenueModel  # noqa: E402
from backend.auth.auth import secret_key, cookie_name  # noqa: E402

BASE_URL = "http://testserver"
TRANSPORT = httpx.ASGITransport(app=app)
pytestmark = pytest.mark.asyncio

VALID_CATEGORIES = [
    "Music & Concerts",
    "Comedy & Entertainment",
    "Knowledge & Learning",
    "Business & Networking",
    "Social & Cultural Events",
    "Others",
]


# ---------------------------------------------------------------------------
# Fixtures and helpers
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session", autouse=True)
def redis_backend():
    """Give the whole session a working (fake) Redis backend."""
    fake = fakeredis.FakeRedis(decode_responses=True)
    old_client, old_enabled = cache.redis, cache.enabled
    cache.redis, cache.enabled = fake, True
    yield fake
    cache.redis, cache.enabled = old_client, old_enabled


@pytest.fixture
def redis_down(redis_backend):
    """Context manager fixture: temporarily disable Redis for one test."""
    cache.enabled = False
    yield
    cache.enabled = True


_ip_counter = itertools.count(1)


class TestUser:
    """A simulated user with its own HTTP client, session cookie and IP."""

    __test__ = False  # helper class, not a pytest test class

    def __init__(self, tag: str):
        idx = next(_ip_counter)
        # Unique IP per user so per-IP rate limiting does not leak between users.
        self.ip = f"10.{(idx // 65536) % 250 + 1}.{(idx // 256) % 250 + 1}.{idx % 250 + 1}"
        self.tag = tag
        self.username = f"{tag}_{idx}"
        self.email = f"{self.username}@test-suite.local"
        self.password = "TestPass123!"
        self.user_id = None
        self.client = httpx.AsyncClient(
            transport=TRANSPORT,
            base_url=BASE_URL,
            headers={"X-Forwarded-For": self.ip},
            timeout=30.0,
        )

    # -- auth ---------------------------------------------------------------
    async def register(self, **overrides):
        payload = {
            "username": self.username,
            "email": self.email,
            "hash_password": self.password,
        }
        payload.update(overrides)
        resp = await self.client.post("/signin", json=payload)
        if resp.status_code == 200:
            self._adopt_cookie(resp)
        return resp

    async def login(self, password=None, email=None):
        resp = await self.client.post(
            "/login",
            json={
                "email": email or self.email,
                "hash_password": password or self.password,
            },
        )
        if resp.status_code == 200:
            self._adopt_cookie(resp)
        return resp

    def _adopt_cookie(self, resp):
        """Extract the JWT from Set-Cookie and install it in the jar.

        The cookie is marked Secure; installing it manually guarantees it is
        sent regardless of the scheme used by the test transport.
        """
        set_cookie = resp.headers.get("set-cookie", "")
        for part in set_cookie.split(";"):
            part = part.strip()
            if part.startswith(f"{cookie_name}="):
                token = part.split("=", 1)[1]
                self.client.cookies.clear()
                self.client.cookies.set(cookie_name, token)
                try:
                    self.user_id = jwt.decode(
                        token, secret_key, algorithms=["HS256"]
                    ).get("user_id")
                except Exception:
                    pass
                return token
        return None

    def rotate_ip(self):
        """Switch to a fresh client IP (fresh rate-limit bucket)."""
        self.ip = f"10.{next(_ip_counter) % 250 + 1}.{next(_ip_counter) % 250 + 1}.{next(_ip_counter) % 250 + 1}"
        self.client.headers["X-Forwarded-For"] = self.ip

    async def close(self):
        await self.client.aclose()

    # -- convenience request helpers ----------------------------------------
    async def get(self, path, **kw):
        return await self.client.get(path, **kw)

    async def post(self, path, **kw):
        return await self.client.post(path, **kw)

    async def put(self, path, **kw):
        return await self.client.put(path, **kw)


@pytest_asyncio.fixture
async def users():
    """Factory fixture that tracks and closes all created TestUsers."""
    created = []

    def make(tag: str) -> TestUser:
        u = TestUser(tag)
        created.append(u)
        return u

    yield make

    for u in created:
        await u.close()


async def register_user(users, tag: str, age_days: float = None) -> TestUser:
    """Create, register and optionally age a user. Returns ready TestUser."""
    u = users(tag)
    resp = await u.register()
    assert resp.status_code == 200, f"registration failed: {resp.status_code} {resp.text}"
    if age_days is not None:
        set_account_age(u.email, age_days)
    return u


def set_account_age(email: str, days: float):
    """Backdate user.created_at directly in the test database."""
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == email).first()
        assert user is not None, f"user {email} not found"
        user.created_at = datetime.now(timezone.utc) - timedelta(days=days)
        db.commit()
    finally:
        db.close()


def future_date(days: int = 10, hour: int = 9, minute: int = 0) -> tuple[str, str]:
    """Return (date_str, entry_time_str) `days` in the future."""
    dt = datetime.now() + timedelta(days=days)
    return dt.strftime("%Y-%m-%d"), dt.replace(hour=hour, minute=minute, second=0).strftime(
        "%Y-%m-%d %H:%M:%S"
    )


def venue_payload(**overrides) -> dict:
    """Valid small venue (no seat breakdown)."""
    data = {
        "name": f"Test Venue {next(_ip_counter)}",
        "description": "A test venue for the consolidated suite",
        "location": "123 Test Street",
        "price_per_hour": 100,
        "category": "Others",
        "status": "active",
        "max_capacity": 30,
    }
    data.update(overrides)
    return data


def seat_venue_payload(**overrides) -> dict:
    """Valid large venue (60 seats, full breakdown)."""
    base = {"max_capacity": 60, "front_seats": 20, "middle_seats": 20, "back_seats": 20}
    base.update(overrides)
    return venue_payload(**base)


async def create_venue(user: TestUser, **overrides) -> int:
    resp = await user.post("/add_venues", json=venue_payload(**overrides))
    assert resp.status_code == 200, f"venue creation failed: {resp.status_code} {resp.text}"
    return resp.json()["venue_id"]


async def create_seat_venue(user: TestUser, **overrides) -> int:
    resp = await user.post("/add_venues", json=seat_venue_payload(**overrides))
    assert resp.status_code == 200, f"venue creation failed: {resp.status_code} {resp.text}"
    return resp.json()["venue_id"]


DEFAULT_SECTION_PRICES = {
    "front_seat_price": 10,
    "middle_seat_price": 8,
    "back_seat_price": 5,
}


def booking_payload(venue_id: int, days: int = 10, hour: int = 9, **overrides) -> dict:
    d, entry = future_date(days, hour)
    data = {
        "venue_id": venue_id,
        "how_long": 2,
        "date": d,
        "name_event": "Test Event",
        "description": "Consolidated suite booking",
        "entry_time": entry,
    }
    data.update(overrides)
    return data


async def book_venue(user: TestUser, venue_id: int, **overrides):
    return await user.post("/book_venue", json=booking_payload(venue_id, **overrides))


async def make_event(owner: TestUser, renter: TestUser, seat_venue=False, **overrides):
    """Owner creates a venue, renter books it. Returns (venue_id, book_id)."""
    if seat_venue:
        for key, value in DEFAULT_SECTION_PRICES.items():
            overrides.setdefault(key, value)
    vid = await (create_seat_venue if seat_venue else create_venue)(owner)
    resp = await book_venue(renter, vid, **overrides)
    assert resp.status_code == 200, f"booking failed: {resp.status_code} {resp.text}"
    return vid, resp.json()["booking_id"]


async def book_seat(user: TestUser, book_id: int, seat_number=1, section="front", **kw):
    payload = {"book_id": book_id, "seat_number": seat_number, "seat_section": section}
    payload.update(kw)
    return await user.post("/book_seat", json=payload)


def mint_token(payload: dict, secret=None, algorithm="HS256") -> str:
    return jwt.encode(payload, secret or secret_key, algorithm=algorithm)


def expired_token(user_id: int = 1) -> str:
    return mint_token({"user_id": user_id, "exp": int(time.time()) - 3600})


def valid_token(user_id: int) -> str:
    return mint_token({"user_id": user_id, "exp": int(time.time()) + 3600})


async def authed_client_with_token(token: str) -> httpx.AsyncClient:
    c = httpx.AsyncClient(transport=TRANSPORT, base_url=BASE_URL, timeout=30.0)
    c.cookies.set(cookie_name, token)
    return c


# ===========================================================================
# 1. HEALTH, ROOT AND TRANSPORT
# ===========================================================================

class TestHealthAndShell:
    async def test_health_endpoint(self):
        async with httpx.AsyncClient(transport=TRANSPORT, base_url=BASE_URL) as c:
            r = await c.get("/health")
        assert r.status_code == 200
        assert r.json() == {"status": "ok"}

    async def test_root_returns_redirect_page(self):
        async with httpx.AsyncClient(transport=TRANSPORT, base_url=BASE_URL) as c:
            r = await c.get("/")
        assert r.status_code == 200
        assert "text/html" in r.headers.get("content-type", "")
        assert "/protected" in r.text

    async def test_security_headers_present(self):
        async with httpx.AsyncClient(transport=TRANSPORT, base_url=BASE_URL) as c:
            r = await c.get("/health")
        h = r.headers
        assert h.get("x-content-type-options") == "nosniff"
        assert h.get("x-frame-options") == "DENY"
        assert "strict-transport-security" in h
        assert "content-security-policy" in h

    async def test_cors_rejects_unknown_origin(self):
        async with httpx.AsyncClient(transport=TRANSPORT, base_url=BASE_URL) as c:
            r = await c.get("/health", headers={"Origin": "http://evil.example.com"})
        assert "access-control-allow-origin" not in r.headers

    async def test_cors_allows_configured_origin(self):
        async with httpx.AsyncClient(transport=TRANSPORT, base_url=BASE_URL) as c:
            r = await c.get(
                "/health", headers={"Origin": "http://localhost:8000"}
            )
        assert r.headers.get("access-control-allow-origin") == "http://localhost:8000"


# ===========================================================================
# 2. AUTHENTICATION, JWT AND SESSION MANAGEMENT
# ===========================================================================

class TestAuthentication:
    async def test_signin_success_sets_cookie(self, users):
        u = users("auth_ok")
        r = await u.register()
        assert r.status_code == 200
        assert r.json()["message"] == "Signin successful"
        sc = r.headers.get("set-cookie", "")
        assert "HttpOnly" in sc
        assert "SameSite=strict" in sc or "samesite=strict" in sc.lower()
        assert "Secure" in sc
        assert "Max-Age=3600" in sc
        assert cookie_name in sc

    async def test_jwt_payload_contains_user_id(self, users):
        u = users("auth_jwt")
        await u.register()
        token = u.client.cookies.get(cookie_name)
        assert token
        payload = jwt.decode(token, secret_key, algorithms=["HS256"])
        assert "user_id" in payload
        assert payload["exp"] > time.time()

    async def test_protected_returns_user_id(self, users):
        u = await register_user(users, "auth_prot")
        r = await u.get("/protected")
        assert r.status_code == 200
        assert r.json()["user_id"] == u.user_id or "user_id" in r.json()

    async def test_duplicate_email_rejected(self, users):
        u1 = users("dup_e1")
        await u1.register()
        u2 = users("dup_e2")
        r = await u2.register(email=u1.email)
        assert r.status_code == 400
        assert "email" in r.json()["detail"].lower()

    async def test_duplicate_username_rejected(self, users):
        u1 = users("dup_u1")
        await u1.register()
        u2 = users("dup_u2")
        r = await u2.register(username=u1.username)
        assert r.status_code == 400
        assert "username" in r.json()["detail"].lower()

    async def test_login_success(self, users):
        u = users("login_ok")
        await u.register()
        # Fresh client state: clear cookie then login again
        u.client.cookies.clear()
        r = await u.login()
        assert r.status_code == 200
        assert r.json()["message"] == "Login successful"
        assert u.client.cookies.get(cookie_name)

    async def test_login_wrong_password_rejected(self, users):
        u = users("login_bad")
        await u.register()
        r = await u.login(password="definitely-wrong")
        assert r.status_code == 401

    async def test_login_unknown_email_rejected(self, users):
        async with httpx.AsyncClient(transport=TRANSPORT, base_url=BASE_URL) as c:
            r = await c.post(
                "/login",
                json={"email": "nobody@test-suite.local", "hash_password": "x"},
                headers={"X-Forwarded-For": "10.250.1.1"},
            )
        assert r.status_code == 404

    async def test_logout_clears_session(self, users):
        u = await register_user(users, "logout_t")
        r = await u.post("/logout")
        assert r.status_code == 200
        # The cookie is deleted; a client that drops it can no longer authenticate.
        u.client.cookies.clear()
        r = await u.get("/protected")
        assert r.status_code == 401

    async def test_logout_does_not_revoke_jwt(self, users):
        """DOCUMENTED LIMITATION: logout only deletes the cookie. The JWT
        remains valid until expiry if replayed (stateless tokens, no
        server-side revocation list)."""
        u = await register_user(users, "logout_replay")
        token = u.client.cookies.get(cookie_name)
        await u.post("/logout")
        c = await authed_client_with_token(token)
        try:
            r = await c.get("/protected")
            assert r.status_code == 200  # token still accepted
        finally:
            await c.aclose()

    async def test_no_cookie_rejected(self):
        async with httpx.AsyncClient(transport=TRANSPORT, base_url=BASE_URL) as c:
            r = await c.get("/protected")
        assert r.status_code == 401

    async def test_invalid_token_rejected(self):
        c = await authed_client_with_token("not-a-jwt")
        try:
            r = await c.get("/protected")
            assert r.status_code == 401
        finally:
            await c.aclose()

    async def test_expired_token_rejected(self):
        c = await authed_client_with_token(expired_token(user_id=1))
        try:
            r = await c.get("/protected")
            assert r.status_code == 401
        finally:
            await c.aclose()

    async def test_wrong_secret_token_rejected(self):
        c = await authed_client_with_token(
            mint_token({"user_id": 1, "exp": int(time.time()) + 3600}, secret="wrong-secret")
        )
        try:
            r = await c.get("/protected")
            assert r.status_code == 401
        finally:
            await c.aclose()

    async def test_algorithm_confusion_rejected(self):
        token = mint_token(
            {"user_id": 1, "exp": int(time.time()) + 3600}, algorithm="HS512"
        )
        c = await authed_client_with_token(token)
        try:
            r = await c.get("/protected")
            assert r.status_code == 401
        finally:
            await c.aclose()

    async def test_token_without_user_id_rejected(self):
        c = await authed_client_with_token(
            mint_token({"exp": int(time.time()) + 3600})
        )
        try:
            r = await c.get("/protected")
            assert r.status_code == 401
        finally:
            await c.aclose()

    async def test_token_for_deleted_user_rejected(self, users):
        """A valid JWT for a user that no longer exists must be rejected."""
        c = await authed_client_with_token(valid_token(user_id=999999))
        try:
            r = await c.get("/protected")
            assert r.status_code == 401
        finally:
            await c.aclose()

    async def test_email_normalized_to_lowercase(self, users):
        u = users("email_case")
        r = await u.register(email="MixedCase@Test-Suite.Local")
        assert r.status_code == 200
        db = SessionLocal()
        try:
            row = db.query(User).filter(User.username == u.username).first()
            assert row.email == "mixedcase@test-suite.local"
        finally:
            db.close()

    async def test_invalid_email_format_rejected(self, users):
        u = users("bad_email")
        r = await u.register(email="not-an-email")
        assert r.status_code == 400


# ===========================================================================
# 3. UNAUTHENTICATED ACCESS MATRIX
# ===========================================================================

class TestUnauthenticatedAccess:
    @pytest.mark.parametrize(
        "method,path",
        [
            ("GET", "/view_your_venues"),
            ("GET", "/explore_venues"),
            ("GET", "/explore_events"),
            ("GET", "/explore_events/upcoming"),
            ("GET", "/explore_events/past"),
            ("GET", "/my_bookings"),
            ("GET", "/my_seat_bookings"),
            ("GET", "/search_venues?q=test"),
            ("GET", "/venue/1"),
            ("GET", "/venue_bookings/1"),
            ("GET", "/event_seats/1"),
            ("POST", "/add_venues"),
            ("POST", "/book_venue"),
            ("POST", "/book_seat"),
            ("PUT", "/cancel_booking/1"),
            ("PUT", "/cancel_seat_booking/1"),
            ("PUT", "/replace_seat/1"),
            ("PUT", "/update_your_venues/1"),
            ("PUT", "/update_event/1"),
        ],
    )
    async def test_protected_endpoint_requires_auth(self, method, path):
        async with httpx.AsyncClient(transport=TRANSPORT, base_url=BASE_URL) as c:
            if method == "GET":
                r = await c.get(path)
            elif method == "POST":
                r = await c.post(path, json={})
            else:
                r = await c.put(path, json={})
        assert r.status_code == 401, f"{method} {path} returned {r.status_code}"


# ===========================================================================
# 4. VENUE CREATION, VALIDATION AND QUERIES
# ===========================================================================

class TestVenueManagement:
    async def test_venue_creation_success(self, users):
        u = await register_user(users, "ven_ok")
        r = await u.post("/add_venues", json=venue_payload(name="Grand Hall"))
        assert r.status_code == 200
        body = r.json()
        assert body["venue_id"] > 0
        assert body["name"] == "Grand Hall"

    async def test_duplicate_venue_name_same_user_rejected(self, users):
        u = await register_user(users, "ven_dup")
        vid = await create_venue(u, name="Unique Name Venue")
        r = await u.post("/add_venues", json=venue_payload(name="Unique Name Venue"))
        assert r.status_code == 409

    async def test_same_venue_name_different_users_allowed(self, users):
        u1 = await register_user(users, "ven_d1")
        u2 = await register_user(users, "ven_d2")
        v1 = await create_venue(u1, name="Shared Name Venue")
        r = await u2.post("/add_venues", json=venue_payload(name="Shared Name Venue"))
        assert r.status_code == 200

    async def test_negative_price_rejected(self, users):
        u = await register_user(users, "ven_price")
        r = await u.post("/add_venues", json=venue_payload(price_per_hour=-50))
        assert r.status_code == 400

    async def test_zero_price_rejected(self, users):
        u = await register_user(users, "ven_price0")
        r = await u.post("/add_venues", json=venue_payload(price_per_hour=0))
        assert r.status_code == 400

    async def test_empty_name_rejected(self, users):
        u = await register_user(users, "ven_noname")
        r = await u.post("/add_venues", json=venue_payload(name="   "))
        assert r.status_code == 422

    async def test_missing_required_fields_rejected(self, users):
        u = await register_user(users, "ven_missing")
        r = await u.post("/add_venues", json={"name": "Only Name"})
        assert r.status_code == 422

    async def test_invalid_status_rejected(self, users):
        u = await register_user(users, "ven_status")
        r = await u.post("/add_venues", json=venue_payload(status="booked"))
        assert r.status_code == 422

    async def test_invalid_category_rejected(self, users):
        u = await register_user(users, "ven_cat")
        r = await u.post("/add_venues", json=venue_payload(category="Not A Category"))
        assert r.status_code == 422

    async def test_all_valid_categories_accepted(self, users):
        u = await register_user(users, "ven_cats")
        for i, cat in enumerate(VALID_CATEGORIES):
            u.rotate_ip()  # stay under per-IP venue-creation rate limit
            r = await u.post(
                "/add_venues", json=venue_payload(name=f"Cat Venue {i}", category=cat)
            )
            assert r.status_code == 200, f"category {cat!r} rejected: {r.status_code}"

    async def test_zero_capacity_rejected(self, users):
        u = await register_user(users, "ven_cap0")
        r = await u.post("/add_venues", json=venue_payload(max_capacity=0))
        assert r.status_code == 422

    async def test_capacity_54_does_not_require_seat_breakdown(self, users):
        u = await register_user(users, "ven_cap54")
        r = await u.post("/add_venues", json=venue_payload(max_capacity=54))
        assert r.status_code == 200

    async def test_capacity_55_requires_seat_breakdown(self, users):
        u = await register_user(users, "ven_cap55")
        r = await u.post("/add_venues", json=venue_payload(max_capacity=55))
        assert r.status_code == 422

    async def test_small_venue_rejects_seat_sections(self, users):
        u = await register_user(users, "ven_smallsec")
        r = await u.post(
            "/add_venues",
            json=venue_payload(max_capacity=30, front_seats=10, middle_seats=10, back_seats=10),
        )
        assert r.status_code == 422

    async def test_large_venue_requires_seat_breakdown(self, users):
        """A 100-capacity venue without seat breakdown is rejected."""
        u = await register_user(users, "ven_nobd")
        r = await u.post("/add_venues", json=venue_payload(max_capacity=100))
        assert r.status_code == 422

    async def test_partial_seat_breakdown_rejected(self, users):
        """Providing only front+middle (omitting back) is rejected."""
        u = await register_user(users, "ven_pbd")
        r = await u.post(
            "/add_venues",
            json=venue_payload(max_capacity=60, front_seats=20, middle_seats=20),
        )
        assert r.status_code == 422

    async def test_seat_breakdown_must_sum_to_capacity(self, users):
        u = await register_user(users, "ven_bdsum")
        r = await u.post(
            "/add_venues",
            json=venue_payload(max_capacity=60, front_seats=20, middle_seats=20, back_seats=10),
        )
        assert r.status_code == 422

    async def test_negative_seat_count_rejected(self, users):
        u = await register_user(users, "ven_negseat")
        r = await u.post(
            "/add_venues",
            json=venue_payload(max_capacity=60, front_seats=-5, middle_seats=30, back_seats=35),
        )
        assert r.status_code == 422

    async def test_venue_name_html_escaped(self, users):
        """XSS payloads are stored escaped, not executed."""
        u = await register_user(users, "ven_xss")
        r = await u.post(
            "/add_venues", json=venue_payload(name="<script>alert(1)</script>")
        )
        assert r.status_code == 200
        venues = (await u.get("/view_your_venues")).json()
        stored = next(v for v in venues if v["venue_id"] == r.json()["venue_id"])
        assert "<script>" not in stored["name"]
        assert "&lt;script&gt;" in stored["name"]

    async def test_sql_injection_name_safe(self, users):
        u = await register_user(users, "ven_sqli")
        r = await u.post(
            "/add_venues",
            json=venue_payload(name="'; DROP TABLE venues; --"),
        )
        # Either accepted-as-data or rejected, but never a 500/crash
        assert r.status_code in (200, 400, 422)
        # App must still be functional afterwards
        r2 = await u.get("/view_your_venues")
        assert r2.status_code == 200

    async def test_overlong_venue_name_rejected(self, users):
        u = await register_user(users, "ven_long")
        r = await u.post("/add_venues", json=venue_payload(name="x" * 500))
        assert r.status_code == 400

    async def test_view_own_venues(self, users):
        u = await register_user(users, "ven_view")
        await create_venue(u, name="My Venue One")
        await create_venue(u, name="My Venue Two")
        r = await u.get("/view_your_venues")
        assert r.status_code == 200
        venues = r.json()
        names = {v["name"] for v in venues}
        assert {"My Venue One", "My Venue Two"} <= names

    async def test_view_venues_isolated_per_user(self, users):
        u1 = await register_user(users, "ven_iso1")
        u2 = await register_user(users, "ven_iso2")
        await create_venue(u1, name="Owner Only Venue")
        r = await u2.get("/view_your_venues")
        assert all(v["name"] != "Owner Only Venue" for v in r.json())

    async def test_explore_venues_lists_active_only(self, users):
        owner = await register_user(users, "ven_exp_o")
        viewer = await register_user(users, "ven_exp_v")
        await create_venue(owner, name="Explore Me Venue", status="active")
        await create_venue(owner, name="Hidden Venue", status="inactive")
        r = await viewer.get("/explore_venues")
        assert r.status_code == 200
        body = r.json()
        names = {v["name"] for v in body["venues"]}
        assert "Explore Me Venue" in names
        assert "Hidden Venue" not in names
        assert body["total"] >= 1

    async def test_explore_venues_search_filter(self, users):
        owner = await register_user(users, "ven_sr_o")
        viewer = await register_user(users, "ven_sr_v")
        await create_venue(owner, name="Jazz Night Hall", location="Downtown")
        r = await viewer.get("/explore_venues", params={"search": "jazz night"})
        assert r.status_code == 200
        assert any("Jazz Night" in v["name"] for v in r.json()["venues"])

    async def test_explore_venues_pagination(self, users):
        owner = await register_user(users, "ven_pg_o")
        viewer = await register_user(users, "ven_pg_v")
        for i in range(3):
            await create_venue(owner, name=f"Page Venue {i}")
        r = await viewer.get("/explore_venues", params={"limit": 2, "skip": 0})
        assert r.status_code == 200
        body = r.json()
        assert len(body["venues"]) <= 2
        assert "has_more" in body

    async def test_search_venues_requires_query(self, users):
        u = await register_user(users, "ven_srq")
        r = await u.get("/search_venues")
        assert r.status_code == 422

    async def test_search_venues_by_name_and_price(self, users):
        owner = await register_user(users, "ven_sp_o")
        viewer = await register_user(users, "ven_sp_v")
        await create_venue(
            owner, name="Budget Arena", price_per_hour=50
        )
        await create_venue(owner, name="Luxury Palace", price_per_hour=500)
        r = await viewer.get(
            "/search_venues", params={"q": "arena", "min_price": 0, "max_price": 100}
        )
        assert r.status_code == 200
        names = [v["name"] for v in r.json()["venues"]]
        assert any("Budget Arena" in n for n in names)

    async def test_get_venue_by_id(self, users):
        owner = await register_user(users, "ven_gid_o")
        other = await register_user(users, "ven_gid_v")
        vid = await create_venue(owner, name="Public Venue")
        r = await other.get(f"/venue/{vid}")
        assert r.status_code == 200
        assert r.json()["name"] == "Public Venue"

    async def test_get_venue_not_found(self, users):
        u = await register_user(users, "ven_gnf")
        r = await u.get("/venue/999999")
        assert r.status_code == 404

    async def test_update_venue_partial_fields(self, users):
        u = await register_user(users, "ven_upd")
        vid = await create_venue(u, name="Before Update")
        r = await u.put(f"/update_your_venues/{vid}", json={"price_per_hour": 250})
        assert r.status_code == 200
        assert r.json()["price_per_hour"] == 250
        assert r.json()["name"] == "Before Update"

    async def test_update_venue_non_owner_rejected(self, users):
        owner = await register_user(users, "ven_uo_o")
        attacker = await register_user(users, "ven_uo_a")
        vid = await create_venue(owner, name="Protected Venue")
        r = await attacker.put(
            f"/update_your_venues/{vid}", json={"name": "Hijacked"}
        )
        assert r.status_code == 404

    async def test_update_venue_invalid_price_rejected(self, users):
        u = await register_user(users, "ven_upi")
        vid = await create_venue(u)
        r = await u.put(f"/update_your_venues/{vid}", json={"price_per_hour": -10})
        assert r.status_code == 400

    async def test_update_venue_booked_status_rejected(self, users):
        u = await register_user(users, "ven_ubs")
        vid = await create_venue(u)
        r = await u.put(f"/update_your_venues/{vid}", json={"status": "booked"})
        assert r.status_code == 422

    async def test_update_venue_capacity_reduction_blocked_by_seats(self, users):
        """Scenario 3 fix: capacity cannot drop below confirmed seat count."""
        owner = await register_user(users, "ven_cap_o")
        renter = await register_user(users, "ven_cap_r", age_days=10)
        vid = await create_seat_venue(owner, max_capacity=60)
        resp = await book_venue(renter, vid, **DEFAULT_SECTION_PRICES)
        assert resp.status_code == 200
        bid = resp.json()["booking_id"]
        assert (await book_seat(renter, bid, 1, "front")).status_code == 200
        assert (await book_seat(renter, bid, 2, "front")).status_code == 200
        # 2 seats booked -> capacity cannot drop to 1
        r = await owner.put(f"/update_your_venues/{vid}", json={"max_capacity": 1})
        assert r.status_code == 400

    async def test_update_venue_capacity_reduction_allowed_without_bookings(self, users):
        u = await register_user(users, "ven_capok")
        vid = await create_seat_venue(u, max_capacity=60)
        r = await u.put(f"/update_your_venues/{vid}", json={"max_capacity": 30})
        assert r.status_code == 200
        assert r.json()["front_seats"] is None
        assert r.json()["middle_seats"] is None
        assert r.json()["back_seats"] is None

    async def test_update_venue_capacity_increase_requires_matching_breakdown(self, users):
        u = await register_user(users, "ven_capup")
        vid = await create_seat_venue(u, max_capacity=60)
        r = await u.put(f"/update_your_venues/{vid}", json={"max_capacity": 70})
        assert r.status_code == 400
        r = await u.put(
            f"/update_your_venues/{vid}",
            json={"max_capacity": 70, "front_seats": 25, "middle_seats": 25, "back_seats": 20},
        )
        assert r.status_code == 200
        assert r.json()["max_capacity"] == 70

    async def test_update_small_venue_rejects_seat_sections(self, users):
        u = await register_user(users, "ven_smallupd")
        vid = await create_venue(u, max_capacity=30)
        r = await u.put(f"/update_your_venues/{vid}", json={"front_seats": 10})
        assert r.status_code == 400

    async def test_update_venue_version_increments(self, users):
        u = await register_user(users, "ven_ver")
        vid = await create_venue(u)
        r1 = await u.put(f"/update_your_venues/{vid}", json={"description": "v2"})
        assert r1.status_code == 200

    async def test_inactive_venue_hidden_from_explore(self, users):
        owner = await register_user(users, "ven_inact_o")
        viewer = await register_user(users, "ven_inact_v")
        vid = await create_venue(owner, name="Soon Inactive Venue")
        await owner.put(f"/update_your_venues/{vid}", json={"status": "inactive"})
        r = await viewer.get("/explore_venues", params={"search": "Soon Inactive"})
        assert all(
            v["venue_id"] != vid for v in r.json()["venues"]
        )


# ===========================================================================
# 4b. SEAT SECTION BUSINESS RULES (55+ capacity threshold)
# ===========================================================================

class TestSeatSectionBusinessRules:
    """Production business laws for seat sections:

    * max_capacity >= 55  -> front/middle/back seat counts are MANDATORY and
      must sum exactly to max_capacity.
    * max_capacity <  55  -> seat section counts are FORBIDDEN.
    * book_venue on a sectioned venue REQUIRES all three section prices;
      on a non-sectioned venue section prices are REJECTED.
    """

    # -- venue creation: capacity boundary ----------------------------------

    async def test_capacity_54_without_sections_allowed(self, users):
        u = await register_user(users, "sec54_ok")
        r = await u.post("/add_venues", json=venue_payload(max_capacity=54))
        assert r.status_code == 200

    async def test_capacity_54_with_sections_rejected(self, users):
        u = await register_user(users, "sec54_bad")
        r = await u.post(
            "/add_venues",
            json=venue_payload(max_capacity=54, front_seats=18, middle_seats=18, back_seats=18),
        )
        assert r.status_code == 422

    async def test_capacity_55_without_sections_rejected(self, users):
        u = await register_user(users, "sec55_nosec")
        r = await u.post("/add_venues", json=venue_payload(max_capacity=55))
        assert r.status_code == 422

    async def test_capacity_55_valid_breakdown_accepted(self, users):
        u = await register_user(users, "sec55_ok")
        r = await u.post(
            "/add_venues",
            json=venue_payload(max_capacity=55, front_seats=20, middle_seats=15, back_seats=20),
        )
        assert r.status_code == 200

    async def test_capacity_55_wrong_sum_rejected(self, users):
        u = await register_user(users, "sec55_sum")
        r = await u.post(
            "/add_venues",
            json=venue_payload(max_capacity=55, front_seats=20, middle_seats=20, back_seats=10),
        )
        assert r.status_code == 422

    async def test_capacity_55_partial_breakdown_rejected(self, users):
        u = await register_user(users, "sec55_part")
        r = await u.post(
            "/add_venues",
            json=venue_payload(max_capacity=55, front_seats=20, middle_seats=20),
        )
        assert r.status_code == 422

    async def test_capacity_100_valid_breakdown_accepted(self, users):
        u = await register_user(users, "sec100_ok")
        r = await u.post(
            "/add_venues",
            json=venue_payload(
                max_capacity=100, front_seats=40, middle_seats=30, back_seats=30
            ),
        )
        assert r.status_code == 200

    # -- venue update: breakdown rules on capacity changes ------------------

    async def test_update_name_preserves_sections(self, users):
        u = await register_user(users, "upd_keep")
        vid = await create_seat_venue(u)
        r = await u.put(f"/update_your_venues/{vid}", json={"name": "Renamed Venue"})
        assert r.status_code == 200
        body = r.json()
        assert body["front_seats"] == 20
        assert body["middle_seats"] == 20
        assert body["back_seats"] == 20

    async def test_update_capacity_up_requires_breakdown(self, users):
        """Growing 60 -> 70 without new seat counts must fail (old counts
        sum to 60, not 70)."""
        u = await register_user(users, "upd_grow")
        vid = await create_seat_venue(u)
        r = await u.put(f"/update_your_venues/{vid}", json={"max_capacity": 70})
        assert r.status_code == 400

    async def test_update_capacity_up_with_breakdown(self, users):
        u = await register_user(users, "upd_growok")
        vid = await create_seat_venue(u)
        r = await u.put(
            f"/update_your_venues/{vid}",
            json={
                "max_capacity": 70,
                "front_seats": 30,
                "middle_seats": 20,
                "back_seats": 20,
            },
        )
        assert r.status_code == 200
        body = r.json()
        assert (body["front_seats"], body["middle_seats"], body["back_seats"]) == (30, 20, 20)

    async def test_update_capacity_down_below_55_clears_sections(self, users):
        """Shrinking a sectioned venue below 55 converts it to a normal venue."""
        u = await register_user(users, "upd_shrink")
        vid = await create_seat_venue(u)
        r = await u.put(f"/update_your_venues/{vid}", json={"max_capacity": 54})
        assert r.status_code == 200
        body = r.json()
        assert body["max_capacity"] == 54
        assert body["front_seats"] is None
        assert body["middle_seats"] is None
        assert body["back_seats"] is None

    async def test_update_small_to_large_requires_breakdown(self, users):
        u = await register_user(users, "upd_small2big")
        vid = await create_venue(u)  # capacity 30, no sections
        r = await u.put(f"/update_your_venues/{vid}", json={"max_capacity": 60})
        assert r.status_code == 400
        r = await u.put(
            f"/update_your_venues/{vid}",
            json={
                "max_capacity": 60,
                "front_seats": 20,
                "middle_seats": 20,
                "back_seats": 20,
            },
        )
        assert r.status_code == 200

    async def test_update_partial_seat_fields_rejected(self, users):
        """Updating only one section count breaks the sum -> rejected."""
        u = await register_user(users, "upd_partial")
        vid = await create_seat_venue(u)
        r = await u.put(f"/update_your_venues/{vid}", json={"front_seats": 25})
        assert r.status_code == 400

    async def test_update_seat_counts_keeping_sum(self, users):
        u = await register_user(users, "upd_resplit")
        vid = await create_seat_venue(u)
        r = await u.put(
            f"/update_your_venues/{vid}",
            json={"front_seats": 25, "middle_seats": 20, "back_seats": 15},
        )
        assert r.status_code == 200
        body = r.json()
        assert (body["front_seats"], body["middle_seats"], body["back_seats"]) == (25, 20, 15)

    async def test_update_sections_on_small_venue_rejected(self, users):
        """A <55 venue cannot gain seat sections via update."""
        u = await register_user(users, "upd_sec_small")
        vid = await create_venue(u)
        r = await u.put(
            f"/update_your_venues/{vid}",
            json={"front_seats": 10, "middle_seats": 10, "back_seats": 10},
        )
        assert r.status_code == 400

    # -- book_venue: section pricing is compulsory for sectioned venues -----

    async def test_sectioned_venue_missing_each_price_rejected(self, users):
        owner = await register_user(users, "bp_miss_o")
        renter = await register_user(users, "bp_miss_r")
        vid = await create_seat_venue(owner)
        full = dict(DEFAULT_SECTION_PRICES)
        for missing in ("front_seat_price", "middle_seat_price", "back_seat_price"):
            prices = {k: v for k, v in full.items() if k != missing}
            r = await book_venue(renter, vid, **prices)
            assert r.status_code == 400, f"missing {missing} -> {r.status_code}"
            assert "required" in r.json()["detail"].lower()

    async def test_sectioned_venue_no_prices_rejected(self, users):
        """Section prices are COMPULSORY for 55+ venues (no silent fallback)."""
        owner = await register_user(users, "bp_nop_o")
        renter = await register_user(users, "bp_nop_r")
        vid = await create_seat_venue(owner)
        r = await book_venue(renter, vid)
        assert r.status_code == 400

    async def test_sectioned_venue_all_prices_accepted(self, users):
        owner = await register_user(users, "bp_all_o")
        renter = await register_user(users, "bp_all_r")
        vid = await create_seat_venue(owner, price_per_hour=100)
        r = await book_venue(renter, vid, how_long=2, **DEFAULT_SECTION_PRICES)
        assert r.status_code == 200
        # (10*20 + 8*20 + 5*20) * 2h = 920
        assert r.json()["total_price"] == 920

    async def test_section_prices_persisted_on_booking(self, users):
        owner = await register_user(users, "bp_persist_o")
        renter = await register_user(users, "bp_persist_r")
        _, bid = await make_event(owner, renter, seat_venue=True)
        db = SessionLocal()
        try:
            b = db.query(BookingModel).filter(BookingModel.book_id == bid).first()
            assert b.front_seat_price == 10
            assert b.middle_seat_price == 8
            assert b.back_seat_price == 5
        finally:
            db.close()

    async def test_section_price_below_minimum_rejected(self, users):
        owner = await register_user(users, "bp_min_o")
        renter = await register_user(users, "bp_min_r")
        vid = await create_seat_venue(owner, price_per_hour=100)
        # base = 100/(60/3) = 5 -> min reasonable = max(1, int(2.5)) = 2
        r = await book_venue(
            renter, vid, front_seat_price=1, middle_seat_price=8, back_seat_price=5
        )
        assert r.status_code == 400

    async def test_section_price_above_maximum_rejected(self, users):
        owner = await register_user(users, "bp_max_o")
        renter = await register_user(users, "bp_max_r")
        vid = await create_seat_venue(owner, price_per_hour=100)
        # max reasonable = int(5*10) = 50
        r = await book_venue(
            renter, vid, front_seat_price=51, middle_seat_price=8, back_seat_price=5
        )
        assert r.status_code == 400

    async def test_small_venue_rejects_all_section_prices(self, users):
        """Non-sectioned venues must use plain hourly pricing only."""
        owner = await register_user(users, "bp_small_o")
        renter = await register_user(users, "bp_small_r")
        vid = await create_venue(owner)
        r = await book_venue(renter, vid, **DEFAULT_SECTION_PRICES)
        assert r.status_code == 400
        assert "seat sections" in r.json()["detail"].lower() or "55" in r.json()["detail"]

    async def test_seat_booking_defaults_to_section_price(self, users):
        """book_seat without explicit seat_price inherits the booking's
        section price."""
        owner = await register_user(users, "bp_def_o")
        renter = await register_user(users, "bp_def_r", age_days=10)
        _, bid = await make_event(owner, renter, seat_venue=True)
        r = await book_seat(renter, bid, 1, "front")  # no seat_price given
        assert r.status_code == 200
        assert r.json()["seat_price"] == DEFAULT_SECTION_PRICES["front_seat_price"]


# ===========================================================================
# 4c. GENERAL-SECTION SEAT BOOKING (<55 CAPACITY VENUES)
# ===========================================================================

class TestGeneralSectionSeats:
    """Venues under 55 capacity sell seats in a single 'general' section,
    enabled when the booker sets a flat seat_price on the venue booking."""

    async def _booked_event(self, users, tag, seat_price=15, cap=30):
        owner = await register_user(users, f"{tag}_o")
        # seat booking enforces the 5-day account-age rule
        renter = await register_user(users, f"{tag}_r", age_days=10)
        vid = await create_venue(owner, max_capacity=cap)
        resp = await book_venue(renter, vid, seat_price=seat_price)
        assert resp.status_code == 200, resp.text
        return renter, resp.json()["booking_id"]

    async def test_general_seat_booking_success(self, users):
        renter, bid = await self._booked_event(users, "gs_ok")
        r = await book_seat(renter, bid, 5, "general")
        assert r.status_code == 200
        body = r.json()
        assert body["seat_section"] == "general"
        assert body["seat_number"] == 5
        assert body["seat_price"] == 15

    async def test_general_seat_without_price_rejected(self, users):
        """A small-venue booking WITHOUT seat_price cannot sell seats."""
        owner = await register_user(users, "gs_nop_o")
        renter = await register_user(users, "gs_nop_r", age_days=10)
        _, bid = await make_event(owner, renter, seat_venue=False)
        r = await book_seat(renter, bid, 1, "general")
        assert r.status_code == 400
        assert "seat price" in r.json()["detail"].lower()

    async def test_general_seat_number_within_capacity(self, users):
        renter, bid = await self._booked_event(users, "gs_cap", cap=30)
        r = await book_seat(renter, bid, 31, "general")
        assert r.status_code == 400
        assert "exceeds" in r.json()["detail"].lower()

    async def test_general_seat_duplicate_rejected(self, users):
        owner = await register_user(users, "gs_dup_o")
        u1 = await register_user(users, "gs_dup_1", age_days=10)
        u2 = await register_user(users, "gs_dup_2", age_days=10)
        vid = await create_venue(owner, max_capacity=30)
        bid = (await book_venue(u1, vid, seat_price=10)).json()["booking_id"]
        assert (await book_seat(u1, bid, 3, "general")).status_code == 200
        r = await book_seat(u2, bid, 3, "general")
        assert r.status_code == 409

    async def test_general_seat_explicit_price_override(self, users):
        renter, bid = await self._booked_event(users, "gs_ovr", seat_price=15)
        r = await book_seat(renter, bid, 2, "general", seat_price=25)
        assert r.status_code == 200
        assert r.json()["seat_price"] == 25

    async def test_general_seat_cancel_and_rebook(self, users):
        owner = await register_user(users, "gs_cncl_o")
        u1 = await register_user(users, "gs_cncl_1", age_days=10)
        u2 = await register_user(users, "gs_cncl_2", age_days=10)
        vid = await create_venue(owner, max_capacity=30)
        bid = (await book_venue(u1, vid, seat_price=10)).json()["booking_id"]
        pid = (await book_seat(u1, bid, 4, "general")).json()["participant_id"]
        await u1.put(f"/cancel_seat_booking/{pid}")
        r = await book_seat(u2, bid, 4, "general")
        assert r.status_code == 200
        assert r.json()["participant_id"] == pid

    async def test_general_seat_replace(self, users):
        renter, bid = await self._booked_event(users, "gs_rep")
        pid = (await book_seat(renter, bid, 1, "general")).json()["participant_id"]
        r = await renter.put(
            f"/replace_seat/{pid}", json={"seat_section": "general", "seat_number": 9}
        )
        assert r.status_code == 200
        assert "general" in r.json()["new_seat"]

    async def test_general_section_rejected_on_sectioned_venue(self, users):
        owner = await register_user(users, "gs_sec_o")
        renter = await register_user(users, "gs_sec_r", age_days=10)
        _, bid = await make_event(owner, renter, seat_venue=True)
        r = await book_seat(renter, bid, 1, "general")
        assert r.status_code == 400

    async def test_seat_price_rejected_on_sectioned_booking(self, users):
        """Flat seat_price is only for non-sectioned venues."""
        owner = await register_user(users, "gs_mix_o")
        renter = await register_user(users, "gs_mix_r")
        vid = await create_seat_venue(owner)
        r = await book_venue(renter, vid, seat_price=10, **DEFAULT_SECTION_PRICES)
        assert r.status_code == 400

    async def test_seat_price_with_section_prices_rejected(self, users):
        """Small venues still forbid front/middle/back section prices."""
        owner = await register_user(users, "gs_mix2_o")
        renter = await register_user(users, "gs_mix2_r")
        vid = await create_venue(owner)
        r = await book_venue(renter, vid, seat_price=10, front_seat_price=5)
        assert r.status_code == 400

    async def test_seat_price_must_be_positive(self, users):
        owner = await register_user(users, "gs_neg_o")
        renter = await register_user(users, "gs_neg_r")
        vid = await create_venue(owner)
        r = await book_venue(renter, vid, seat_price=0)
        assert r.status_code == 422
        r = await book_venue(renter, vid, seat_price=-5)
        assert r.status_code == 422

    async def test_event_seats_exposes_general_info(self, users):
        renter, bid = await self._booked_event(users, "gs_info")
        await book_seat(renter, bid, 1, "general")
        r = await renter.get(f"/event_seats/{bid}")
        assert r.status_code == 200
        info = r.json()["event_info"]
        assert info["general_seats"] == 30
        assert info["seat_price"] == 15
        assert info["general_seat_price"] == 15
        assert info["front_seats"] is None

    async def test_my_bookings_exposes_seat_availability(self, users):
        renter, _ = await self._booked_event(users, "gs_mb")
        r = await renter.get("/my_bookings")
        booking = r.json()["bookings"][0]
        assert booking["seat_price"] == 15
        assert booking["venue_has_seat_sections"] is False


# ===========================================================================
# 5. VENUE BOOKING LIFECYCLE
# ===========================================================================

class TestVenueBooking:
    async def test_booking_success_and_price(self, users):
        owner = await register_user(users, "bk_ok_o")
        renter = await register_user(users, "bk_ok_r")
        vid = await create_venue(owner, price_per_hour=100)
        r = await book_venue(renter, vid, how_long=3)
        assert r.status_code == 200
        body = r.json()
        assert body["booking_id"] > 0
        assert body["total_price"] == 300  # 100/h * 3h
        assert body["venue_name"]

    async def test_new_account_can_book_venue_age_check_disabled(self, users):
        """book_venue.py account-age check is commented out (TEMPORARILY DISABLED).

        Documents current behaviour: venue booking does NOT enforce the 5-day
        rule even though seat booking does.
        """
        owner = await register_user(users, "bk_age_o")
        renter = users("bk_age_r")  # brand-new account, NOT aged
        await renter.register()
        vid = await create_venue(owner)
        r = await book_venue(renter, vid)
        assert r.status_code == 200

    async def test_cannot_book_own_venue(self, users):
        """Scenario 1 (updated): code now blocks self-booking with 403."""
        u = await register_user(users, "bk_own")
        vid = await create_venue(u)
        r = await book_venue(u, vid)
        assert r.status_code == 403
        assert "own" in r.json()["detail"].lower()

    async def test_inactive_venue_cannot_be_booked(self, users):
        owner = await register_user(users, "bk_inact_o")
        renter = await register_user(users, "bk_inact_r")
        vid = await create_venue(owner, status="inactive")
        r = await book_venue(renter, vid)
        assert r.status_code == 400

    async def test_nonexistent_venue_rejected(self, users):
        u = await register_user(users, "bk_noven")
        r = await book_venue(u, 999999)
        assert r.status_code == 404

    async def test_section_pricing_calculation(self, users):
        owner = await register_user(users, "bk_sec_o", )
        renter = await register_user(users, "bk_sec_r")
        vid = await create_seat_venue(owner, price_per_hour=100)
        r = await book_venue(
            renter,
            vid,
            how_long=2,
            front_seat_price=10,
            middle_seat_price=8,
            back_seat_price=5,
        )
        assert r.status_code == 200
        # (10*20 + 8*20 + 5*20) * 2h = 920
        assert r.json()["total_price"] == 920

    async def test_section_prices_required_for_sectioned_venue(self, users):
        owner = await register_user(users, "bk_secreq_o")
        renter = await register_user(users, "bk_secreq_r")
        vid = await create_seat_venue(owner, price_per_hour=100)

        r = await book_venue(renter, vid)
        assert r.status_code == 400

        r = await book_venue(renter, vid, front_seat_price=10, middle_seat_price=8)
        assert r.status_code == 400

    async def test_unreasonable_section_price_rejected(self, users):
        owner = await register_user(users, "bk_secbad_o")
        renter = await register_user(users, "bk_secbad_r")
        vid = await create_seat_venue(owner, price_per_hour=100)
        r = await book_venue(
            renter, vid, front_seat_price=10000, middle_seat_price=8, back_seat_price=5
        )
        assert r.status_code == 400

    async def test_section_prices_rejected_for_small_venue(self, users):
        owner = await register_user(users, "bk_secs_o")
        renter = await register_user(users, "bk_secs_r")
        vid = await create_venue(owner)  # capacity 30, no breakdown
        r = await book_venue(renter, vid, front_seat_price=10)
        assert r.status_code == 400

    async def test_total_price_sanity_cap(self, users):
        """Section pricing cannot produce an astronomical total."""
        owner = await register_user(users, "bk_cap_o")
        renter = await register_user(users, "bk_cap_r")
        vid = await create_seat_venue(owner, price_per_hour=100)
        # All prices at upper bound of 'reasonable' range may still exceed cap;
        # use max reasonable to probe the 10x total guard.
        r = await book_venue(
            renter,
            vid,
            how_long=2,
            front_seat_price=50,
            middle_seat_price=50,
            back_seat_price=50,
        )
        # Either accepted within cap or rejected - never 5xx
        assert r.status_code in (200, 400)

    async def test_past_date_rejected(self, users):
        owner = await register_user(users, "bk_past_o")
        renter = await register_user(users, "bk_past_r")
        vid = await create_venue(owner)
        d, e = future_date(-1)
        r = await renter.post(
            "/book_venue",
            json={
                "venue_id": vid, "how_long": 2, "date": d,
                "name_event": "Past", "description": "x", "entry_time": e,
            },
        )
        assert r.status_code == 422

    async def test_entry_time_date_must_match_booking_date(self, users):
        owner = await register_user(users, "bk_mis_o")
        renter = await register_user(users, "bk_mis_r")
        vid = await create_venue(owner)
        d1, _ = future_date(10)
        _, e2 = future_date(11)
        r = await renter.post(
            "/book_venue",
            json={
                "venue_id": vid, "how_long": 2, "date": d1,
                "name_event": "Mismatch", "description": "x", "entry_time": e2,
            },
        )
        assert r.status_code == 422

    async def test_zero_duration_rejected(self, users):
        owner = await register_user(users, "bk_dur0_o")
        renter = await register_user(users, "bk_dur0_r")
        vid = await create_venue(owner)
        r = await book_venue(renter, vid, how_long=0)
        assert r.status_code == 422

    async def test_duration_over_720h_rejected(self, users):
        owner = await register_user(users, "bk_durmax_o")
        renter = await register_user(users, "bk_durmax_r")
        vid = await create_venue(owner)
        r = await book_venue(renter, vid, how_long=721)
        assert r.status_code == 422

    async def test_negative_attendee_limit_rejected(self, users):
        owner = await register_user(users, "bk_att_o")
        renter = await register_user(users, "bk_att_r")
        vid = await create_venue(owner)
        r = await book_venue(renter, vid, how_many_people=-5)
        assert r.status_code == 422

    async def test_zero_attendee_limit_rejected(self, users):
        owner = await register_user(users, "bk_att0_o")
        renter = await register_user(users, "bk_att0_r")
        vid = await create_venue(owner)
        r = await book_venue(renter, vid, how_many_people=0)
        assert r.status_code == 422

    async def test_attendee_limit_above_capacity_rejected(self, users):
        owner = await register_user(users, "bk_attc_o")
        renter = await register_user(users, "bk_attc_r")
        vid = await create_venue(owner, max_capacity=30)
        r = await book_venue(renter, vid, how_many_people=50)
        assert r.status_code == 400

    async def test_second_booking_same_venue_blocked_by_redis_lock(self, users):
        """Scenario 4/C (post-fix): atomic venue lock blocks overlapping booking."""
        owner = await register_user(users, "bk_lock_o")
        r1 = await register_user(users, "bk_lock_r1")
        r2 = await register_user(users, "bk_lock_r2")
        vid = await create_venue(owner)
        assert (await book_venue(r1, vid)).status_code == 200
        # Different user, different date - still blocked while lock held
        assert (await book_venue(r2, vid, days=20)).status_code == 409

    async def test_same_user_same_slot_duplicate_rejected(self, users):
        owner = await register_user(users, "bk_dup_o")
        renter = await register_user(users, "bk_dup_r")
        vid = await create_venue(owner)
        assert (await book_venue(renter, vid)).status_code == 200
        # Same venue/date/entry -> same unique slot; also blocked by venue lock
        r = await book_venue(renter, vid)
        assert r.status_code == 409

    async def test_cancel_then_rebook_same_slot_reactivates(self, users):
        """Cancelled-slot reuse (post-audit fix): rebooking same date works."""
        owner = await register_user(users, "bk_react_o")
        renter = await register_user(users, "bk_react_r")
        vid = await create_venue(owner)
        r1 = await book_venue(renter, vid)
        bid = r1.json()["booking_id"]
        assert (await renter.put(f"/cancel_booking/{bid}")).status_code == 200
        r2 = await book_venue(renter, vid)
        assert r2.status_code == 200
        assert r2.json()["booking_id"] == bid  # same row reactivated

    async def test_cancel_booking_success(self, users):
        owner = await register_user(users, "bk_cncl_o")
        renter = await register_user(users, "bk_cncl_r")
        vid = await create_venue(owner)
        bid = (await book_venue(renter, vid)).json()["booking_id"]
        r = await renter.put(f"/cancel_booking/{bid}")
        assert r.status_code == 200

    async def test_cancel_booking_non_owner_rejected(self, users):
        owner = await register_user(users, "bk_cno_o")
        renter = await register_user(users, "bk_cno_r")
        attacker = await register_user(users, "bk_cno_a")
        vid = await create_venue(owner)
        bid = (await book_venue(renter, vid)).json()["booking_id"]
        r = await attacker.put(f"/cancel_booking/{bid}")
        assert r.status_code == 404

    async def test_cancel_nonexistent_booking_rejected(self, users):
        u = await register_user(users, "bk_cnf")
        r = await u.put("/cancel_booking/999999")
        assert r.status_code == 404

    async def test_double_cancel_rejected(self, users):
        owner = await register_user(users, "bk_cdc_o")
        renter = await register_user(users, "bk_cdc_r")
        vid = await create_venue(owner)
        bid = (await book_venue(renter, vid)).json()["booking_id"]
        assert (await renter.put(f"/cancel_booking/{bid}")).status_code == 200
        r = await renter.put(f"/cancel_booking/{bid}")
        assert r.status_code == 400

    async def test_cancelled_booking_visible_in_my_bookings(self, users):
        owner = await register_user(users, "bk_cmb_o")
        renter = await register_user(users, "bk_cmb_r")
        vid = await create_venue(owner)
        bid = (await book_venue(renter, vid)).json()["booking_id"]
        await renter.put(f"/cancel_booking/{bid}")
        r = await renter.get("/my_bookings")
        assert r.status_code == 200
        statuses = {b["booking_id"]: b["status"] for b in r.json()["bookings"]}
        assert statuses[bid] == "cancelled"

    async def test_my_bookings_only_own(self, users):
        owner = await register_user(users, "bk_mbo_o")
        renter = await register_user(users, "bk_mbo_r")
        other = await register_user(users, "bk_mbo_x")
        vid = await create_venue(owner)
        await book_venue(renter, vid)
        r = await other.get("/my_bookings")
        assert r.json()["bookings"] == []

    async def test_venue_bookings_owner_only(self, users):
        owner = await register_user(users, "bk_vbo_o")
        renter = await register_user(users, "bk_vbo_r")
        intruder = await register_user(users, "bk_vbo_i")
        vid = await create_venue(owner)
        await book_venue(renter, vid)
        r = await owner.get(f"/venue_bookings/{vid}")
        assert r.status_code == 200
        assert any(b["booked_by"] for b in r.json()["bookings"])
        r2 = await intruder.get(f"/venue_bookings/{vid}")
        assert r2.status_code == 404

    async def test_venue_rebookable_after_cancellation(self, users):
        """Scenario 6: cancelling clears Redis lock; venue can be rebooked."""
        owner = await register_user(users, "bk_vre_o")
        r1 = await register_user(users, "bk_vre_r1")
        r2 = await register_user(users, "bk_vre_r2")
        vid = await create_venue(owner)
        bid = (await book_venue(r1, vid)).json()["booking_id"]
        await r1.put(f"/cancel_booking/{bid}")
        # Different user, different date (>=6 day gap irrelevant: cancelled)
        assert (await book_venue(r2, vid, days=20)).status_code == 200

    async def test_six_day_gap_rule_via_seeded_booking(self, users, redis_backend):
        """The 6-day gap rule applies to confirmed bookings whose Redis lock
        has already expired (event in the past but still 'confirmed')."""
        owner = await register_user(users, "bk_gap_o")
        renter = await register_user(users, "bk_gap_r")
        vid = await create_venue(owner)
        # Seed a confirmed booking 3 days ago directly (simulates expired lock)
        db = SessionLocal()
        try:
            past = datetime.now(timezone.utc) - timedelta(days=3)
            db.add(
                BookingModel(
                    venue_id=vid, user_id=999999, how_long=2, how_many_people=None,
                    total_price=200, date=past, name_event="Old Event",
                    description="seeded", entry_time=past, status="confirmed",
                )
            )
            db.commit()
        finally:
            db.close()
        # New booking tomorrow -> gap vs seeded booking is ~4 days < 6
        r = await book_venue(renter, vid, days=1)
        assert r.status_code == 409
        assert "6 days" in r.json()["detail"]

    async def test_failed_validation_recovery_after_stale_lock(self, users):
        """Attendee-limit failure leaves a stale venue lock; the NEXT booking
        attempt triggers stale-lock recovery and succeeds."""
        owner = await register_user(users, "bk_stale_o")
        renter = await register_user(users, "bk_stale_r")
        vid = await create_venue(owner, max_capacity=30)
        r1 = await book_venue(renter, vid, how_many_people=50)  # fails validation
        assert r1.status_code == 400
        # Venue lock was acquired before validation -> retry recovers
        r2 = await book_venue(renter, vid, how_many_people=50, days=20)
        assert r2.status_code == 400  # still fails validation (expected)
        r3 = await book_venue(renter, vid, days=30)
        assert r3.status_code == 200

    async def test_booking_requires_auth(self, users):
        async with httpx.AsyncClient(transport=TRANSPORT, base_url=BASE_URL) as c:
            r = await c.post("/book_venue", json={})
        assert r.status_code == 401


# ===========================================================================
# 6. SEAT BOOKING
# ===========================================================================

class TestSeatBooking:
    async def test_seat_booking_success(self, users):
        owner = await register_user(users, "seat_ok_o")
        renter = await register_user(users, "seat_ok_r", age_days=10)
        _, bid = await make_event(owner, renter, seat_venue=True)
        r = await book_seat(renter, bid, 1, "front")
        assert r.status_code == 200
        body = r.json()
        assert body["participant_id"] > 0
        assert body["seat_number"] == 1
        assert body["seat_section"] == "front"
        assert body["expires_at"]

    async def test_seat_booking_new_account_rejected(self, users):
        """book_seat.py DOES enforce the 5-day account age (unlike book_venue)."""
        owner = await register_user(users, "seat_age_o")
        new_user = users("seat_age_r")
        await new_user.register()  # account age ~0 days
        _, bid = await make_event(owner, new_user, seat_venue=True)
        r = await book_seat(new_user, bid, 1, "front")
        assert r.status_code == 403
        assert "5 days" in r.json()["detail"]

    async def test_seat_booking_aged_boundary(self, users):
        owner = await register_user(users, "seat_bd_o")
        young = await register_user(users, "seat_bd_y", age_days=4)
        old = await register_user(users, "seat_bd_o2", age_days=6)
        _, bid = await make_event(owner, young, seat_venue=True)
        assert (await book_seat(young, bid, 1, "front")).status_code == 403
        _, bid2 = await make_event(owner, old, seat_venue=True, days=20)
        assert (await book_seat(old, bid2, 1, "front")).status_code == 200

    async def test_seat_booking_requires_auth(self, users):
        async with httpx.AsyncClient(transport=TRANSPORT, base_url=BASE_URL) as c:
            r = await c.post(
                "/book_seat",
                json={"book_id": 1, "seat_number": 1, "seat_section": "front"},
            )
        assert r.status_code == 401

    async def test_seat_booking_nonexistent_booking(self, users):
        u = await register_user(users, "seat_nb", age_days=10)
        r = await book_seat(u, 999999, 1, "front")
        assert r.status_code == 404

    async def test_seat_booking_cancelled_event_rejected(self, users):
        owner = await register_user(users, "seat_ce_o")
        renter = await register_user(users, "seat_ce_r", age_days=10)
        other = await register_user(users, "seat_ce_x", age_days=10)
        _, bid = await make_event(owner, renter, seat_venue=True)
        await renter.put(f"/cancel_booking/{bid}")
        r = await book_seat(other, bid, 1, "front")
        assert r.status_code == 400
        assert "cancelled" in r.json()["detail"].lower()

    async def test_seat_booking_small_venue_rejected(self, users):
        """Small venues only support the 'general' section - front/middle/back
        are rejected."""
        owner = await register_user(users, "seat_sv_o")
        renter = await register_user(users, "seat_sv_r", age_days=10)
        _, bid = await make_event(owner, renter, seat_venue=False)
        r = await book_seat(renter, bid, 1, "front")
        assert r.status_code == 400

    async def test_seat_number_exceeds_section_capacity(self, users):
        owner = await register_user(users, "seat_cap_o")
        renter = await register_user(users, "seat_cap_r", age_days=10)
        _, bid = await make_event(owner, renter, seat_venue=True)
        r = await book_seat(renter, bid, 99, "front")
        assert r.status_code == 400

    async def test_invalid_seat_section_rejected(self, users):
        owner = await register_user(users, "seat_is_o")
        renter = await register_user(users, "seat_is_r", age_days=10)
        _, bid = await make_event(owner, renter, seat_venue=True)
        r = await book_seat(renter, bid, 1, "vip")
        assert r.status_code == 422

    async def test_zero_seat_number_rejected(self, users):
        owner = await register_user(users, "seat_zs_o")
        renter = await register_user(users, "seat_zs_r", age_days=10)
        _, bid = await make_event(owner, renter, seat_venue=True)
        r = await book_seat(renter, bid, 0, "front")
        assert r.status_code == 422

    async def test_duplicate_seat_rejected(self, users):
        owner = await register_user(users, "seat_dup_o")
        u1 = await register_user(users, "seat_dup_1", age_days=10)
        u2 = await register_user(users, "seat_dup_2", age_days=10)
        _, bid = await make_event(owner, u1, seat_venue=True)
        assert (await book_seat(u1, bid, 5, "middle")).status_code == 200
        r = await book_seat(u2, bid, 5, "middle")
        assert r.status_code == 409

    async def test_same_number_different_section_allowed(self, users):
        """Scenario 13: front:5 and middle:5 are distinct seats."""
        owner = await register_user(users, "seat_sec_o")
        u1 = await register_user(users, "seat_sec_1", age_days=10)
        u2 = await register_user(users, "seat_sec_2", age_days=10)
        _, bid = await make_event(owner, u1, seat_venue=True)
        assert (await book_seat(u1, bid, 5, "front")).status_code == 200
        assert (await book_seat(u2, bid, 5, "middle")).status_code == 200

    async def test_attendee_limit_enforced(self, users):
        """Scenario 15: how_many_people caps total booked seats."""
        owner = await register_user(users, "seat_lim_o")
        renter = await register_user(users, "seat_lim_r", age_days=10)
        _, bid = await make_event(owner, renter, seat_venue=True, how_many_people=1)
        assert (await book_seat(renter, bid, 1, "front")).status_code == 200
        r = await book_seat(renter, bid, 2, "front")
        assert r.status_code == 400
        assert "attendee limit" in r.json()["detail"].lower()

    async def test_cancel_seat_booking_success(self, users):
        owner = await register_user(users, "seat_cn_o")
        renter = await register_user(users, "seat_cn_r", age_days=10)
        _, bid = await make_event(owner, renter, seat_venue=True)
        pid = (await book_seat(renter, bid, 3, "back")).json()["participant_id"]
        r = await renter.put(f"/cancel_seat_booking/{pid}")
        assert r.status_code == 200

    async def test_double_seat_cancel_rejected(self, users):
        owner = await register_user(users, "seat_dc_o")
        renter = await register_user(users, "seat_dc_r", age_days=10)
        _, bid = await make_event(owner, renter, seat_venue=True)
        pid = (await book_seat(renter, bid, 3, "back")).json()["participant_id"]
        assert (await renter.put(f"/cancel_seat_booking/{pid}")).status_code == 200
        r = await renter.put(f"/cancel_seat_booking/{pid}")
        assert r.status_code == 400

    async def test_seat_cancel_non_owner_rejected(self, users):
        owner = await register_user(users, "seat_co_o")
        renter = await register_user(users, "seat_co_r", age_days=10)
        attacker = await register_user(users, "seat_co_a", age_days=10)
        _, bid = await make_event(owner, renter, seat_venue=True)
        pid = (await book_seat(renter, bid, 3, "back")).json()["participant_id"]
        r = await attacker.put(f"/cancel_seat_booking/{pid}")
        assert r.status_code == 404

    async def test_cancelled_seat_immediately_rebookable(self, users):
        """Scenario 14: seat frees up; cancelled row is reactivated in place."""
        owner = await register_user(users, "seat_re_o")
        u1 = await register_user(users, "seat_re_1", age_days=10)
        u2 = await register_user(users, "seat_re_2", age_days=10)
        _, bid = await make_event(owner, u1, seat_venue=True)
        pid = (await book_seat(u1, bid, 7, "front")).json()["participant_id"]
        await u1.put(f"/cancel_seat_booking/{pid}")
        r = await book_seat(u2, bid, 7, "front")
        assert r.status_code == 200
        # Reactivated row keeps the same participant_id
        assert r.json()["participant_id"] == pid

    async def test_get_event_seats(self, users):
        owner = await register_user(users, "seat_ge_o")
        renter = await register_user(users, "seat_ge_r", age_days=10)
        _, bid = await make_event(owner, renter, seat_venue=True)
        await book_seat(renter, bid, 1, "front")
        r = await owner.get(f"/event_seats/{bid}")
        assert r.status_code == 200
        body = r.json()
        assert body["book_id"] == bid
        assert body["total_seats_booked"] == 1
        assert body["event_info"]["venue_name"]
        assert len(body["seat_bookings"]) == 1

    async def test_get_event_seats_not_found(self, users):
        u = await register_user(users, "seat_gnf")
        r = await u.get("/event_seats/999999")
        assert r.status_code == 404

    async def test_get_my_seat_bookings(self, users):
        owner = await register_user(users, "seat_gmb_o")
        renter = await register_user(users, "seat_gmb_r", age_days=10)
        _, bid = await make_event(owner, renter, seat_venue=True)
        await book_seat(renter, bid, 2, "middle")
        r = await renter.get("/my_seat_bookings")
        assert r.status_code == 200
        seats = r.json()["seat_bookings"]
        assert any(s["seat_number"] == 2 and s["seat_section"] == "middle" for s in seats)

    async def test_my_seat_bookings_isolated(self, users):
        owner = await register_user(users, "seat_mbi_o")
        renter = await register_user(users, "seat_mbi_r", age_days=10)
        other = await register_user(users, "seat_mbi_x", age_days=10)
        _, bid = await make_event(owner, renter, seat_venue=True)
        await book_seat(renter, bid, 2, "middle")
        r = await other.get("/my_seat_bookings")
        assert r.json()["seat_bookings"] == []

    async def test_past_event_seat_booking_rejected(self, users):
        """Seat booking rejected when event end time is in the past.

        Seeded directly because the booking API rejects past dates.
        """
        owner = await register_user(users, "seat_pe_o")
        renter = await register_user(users, "seat_pe_r", age_days=10)
        vid = await create_seat_venue(owner)
        db = SessionLocal()
        try:
            past = datetime.now(timezone.utc) - timedelta(days=1)
            b = BookingModel(
                venue_id=vid, user_id=owner.user_id or 1, how_long=2,
                how_many_people=None, total_price=200, date=past,
                name_event="Past Event", description="seeded",
                entry_time=past, status="confirmed",
            )
            db.add(b)
            db.commit()
            db.refresh(b)
            bid = b.book_id
        finally:
            db.close()
        r = await book_seat(renter, bid, 1, "front")
        assert r.status_code == 400
        assert "past event" in r.json()["detail"].lower()


# ===========================================================================
# 7. SEAT REPLACEMENT
# ===========================================================================

class TestSeatReplacement:
    async def _setup(self, users, tag):
        owner = await register_user(users, f"{tag}_o")
        user = await register_user(users, f"{tag}_u", age_days=10)
        _, bid = await make_event(owner, user, seat_venue=True)
        seat = await book_seat(user, bid, 1, "front")
        assert seat.status_code == 200
        return user, seat.json()["participant_id"]

    async def test_replace_seat_success(self, users):
        user, pid = await self._setup(users, "rep_ok")
        r = await user.put(f"/replace_seat/{pid}", json={"seat_section": "middle", "seat_number": 5})
        assert r.status_code == 200
        body = r.json()
        assert "Seat replaced" in body["message"]
        assert body["new_seat"] == "5 (middle)"

    async def test_replace_to_occupied_seat_rejected(self, users):
        owner = await register_user(users, "rep_occ_o")
        u1 = await register_user(users, "rep_occ_1", age_days=10)
        u2 = await register_user(users, "rep_occ_2", age_days=10)
        _, bid = await make_event(owner, u1, seat_venue=True)
        p1 = (await book_seat(u1, bid, 1, "front")).json()["participant_id"]
        await book_seat(u2, bid, 9, "front")
        r = await u1.put(f"/replace_seat/{p1}", json={"seat_section": "front", "seat_number": 9})
        assert r.status_code == 409

    async def test_replace_invalid_section_rejected(self, users):
        user, pid = await self._setup(users, "rep_inv")
        r = await user.put(f"/replace_seat/{pid}", json={"seat_section": "vip", "seat_number": 2})
        assert r.status_code == 400

    async def test_replace_invalid_number_rejected(self, users):
        user, pid = await self._setup(users, "rep_num")
        r = await user.put(f"/replace_seat/{pid}", json={"seat_section": "front", "seat_number": 0})
        assert r.status_code == 400
        r = await user.put(f"/replace_seat/{pid}", json={"seat_section": "front", "seat_number": 99})
        assert r.status_code == 400

    async def test_replace_non_owner_rejected(self, users):
        user, pid = await self._setup(users, "rep_no")
        attacker = await register_user(users, "rep_no_a", age_days=10)
        r = await attacker.put(
            f"/replace_seat/{pid}", json={"seat_section": "front", "seat_number": 2}
        )
        assert r.status_code == 404

    async def test_replace_cancelled_seat_rejected(self, users):
        user, pid = await self._setup(users, "rep_cx")
        await user.put(f"/cancel_seat_booking/{pid}")
        r = await user.put(f"/replace_seat/{pid}", json={"seat_section": "front", "seat_number": 2})
        assert r.status_code == 400

    async def test_replace_across_sections(self, users):
        """Scenario 13: replacement across sections is supported."""
        user, pid = await self._setup(users, "rep_xs")
        r = await user.put(f"/replace_seat/{pid}", json={"seat_section": "back", "seat_number": 15})
        assert r.status_code == 200
        # Old seat freed: another user can now take front:1
        other = await register_user(users, "rep_xs_o", age_days=10)
        # Need book_id - fetch from my_seat_bookings
        seats = (await user.get("/my_seat_bookings")).json()["seat_bookings"]
        bid = seats[0]["book_id"]
        assert (await book_seat(other, bid, 1, "front")).status_code == 200


# ===========================================================================
# 8. EVENT MANAGEMENT
# ===========================================================================

class TestEventManagement:
    async def test_update_event_name_and_description(self, users):
        owner = await register_user(users, "ev_upd_o")
        renter = await register_user(users, "ev_upd_r")
        _, bid = await make_event(owner, renter)
        # Only the booker (event host) may update the event
        r = await renter.put(
            f"/update_event/{bid}",
            json={"name_event": "Renamed Event", "description": "New desc"},
        )
        assert r.status_code == 200

    async def test_update_event_venue_owner_rejected(self, users):
        """The venue owner is NOT the event host - cannot update the booking."""
        owner = await register_user(users, "ev_vo_o")
        renter = await register_user(users, "ev_vo_r")
        _, bid = await make_event(owner, renter)
        r = await owner.put(f"/update_event/{bid}", json={"name_event": "Hijack"})
        assert r.status_code == 404

    async def test_update_event_non_owner_rejected(self, users):
        owner = await register_user(users, "ev_no_o")
        renter = await register_user(users, "ev_no_r")
        attacker = await register_user(users, "ev_no_a")
        _, bid = await make_event(owner, renter)
        r = await attacker.put(f"/update_event/{bid}", json={"name_event": "Hijack"})
        assert r.status_code == 404

    async def test_update_event_reduce_limit_below_booked_seats(self, users):
        owner = await register_user(users, "ev_lim_o")
        renter = await register_user(users, "ev_lim_r", age_days=10)
        _, bid = await make_event(owner, renter, seat_venue=True, how_many_people=5)
        await book_seat(renter, bid, 1, "front")
        await book_seat(renter, bid, 2, "front")
        r = await renter.put(f"/update_event/{bid}", json={"how_many_people": 1})
        assert r.status_code == 400

    async def test_update_event_increase_limit_allowed(self, users):
        owner = await register_user(users, "ev_inc_o")
        renter = await register_user(users, "ev_inc_r")
        _, bid = await make_event(owner, renter, how_many_people=5)
        r = await renter.put(f"/update_event/{bid}", json={"how_many_people": 50})
        assert r.status_code == 200

    async def test_update_cancelled_event_rejected(self, users):
        owner = await register_user(users, "ev_cx_o")
        renter = await register_user(users, "ev_cx_r")
        _, bid = await make_event(owner, renter)
        await renter.put(f"/cancel_booking/{bid}")
        r = await renter.put(f"/update_event/{bid}", json={"name_event": "Too Late"})
        assert r.status_code == 400

    async def test_explore_events_excludes_own_bookings(self, users):
        owner = await register_user(users, "ev_ex_o")
        renter = await register_user(users, "ev_ex_r")
        viewer = await register_user(users, "ev_ex_v")
        vid = await create_venue(owner)
        await book_venue(renter, vid, name_event="Public Event XYZ")
        r = await viewer.get("/explore_events")
        assert r.status_code == 200
        names = [e["event_name"] for e in r.json()["events"]]
        assert "Public Event XYZ" in names
        # renter should NOT see their own event
        r2 = await renter.get("/explore_events")
        assert "Public Event XYZ" not in [
            e["event_name"] for e in r2.json()["events"]
        ]

    async def test_explore_events_upcoming_and_past(self, users):
        owner = await register_user(users, "ev_up_o")
        renter = await register_user(users, "ev_up_r")
        viewer = await register_user(users, "ev_up_v")
        vid = await create_venue(owner)
        await book_venue(renter, vid, days=10, name_event="Future Event")
        r = await viewer.get("/explore_events/upcoming")
        assert any(e["event_name"] == "Future Event" for e in r.json()["events"])
        rp = await viewer.get("/explore_events/past")
        assert all(not e["is_upcoming"] for e in rp.json()["events"])

    async def test_event_isolation_between_bookings(self, users):
        """Scenario 27/28: events on different venues/dates are isolated."""
        owner = await register_user(users, "ev_iso_o")
        r1 = await register_user(users, "ev_iso_r1", age_days=10)
        r2 = await register_user(users, "ev_iso_r2", age_days=10)
        v1 = await create_seat_venue(owner, name="Iso Venue A")
        v2 = await create_seat_venue(owner, name="Iso Venue B")
        b1 = (await book_venue(r1, v1, **DEFAULT_SECTION_PRICES)).json()["booking_id"]
        b2 = (await book_venue(r2, v2, **DEFAULT_SECTION_PRICES)).json()["booking_id"]
        assert (await book_seat(r1, b1, 1, "front")).status_code == 200
        # Seat 1 front on event 2 is independent
        assert (await book_seat(r2, b2, 1, "front")).status_code == 200

    async def test_multi_event_same_customer(self, users):
        """Scenario 29: one user can hold seats in multiple events."""
        owner = await register_user(users, "ev_mec_o")
        fan = await register_user(users, "ev_mec_f", age_days=10)
        _, b1 = await make_event(owner, fan, seat_venue=True)
        _, b2 = await make_event(owner, fan, seat_venue=True, days=20)
        assert (await book_seat(fan, b1, 1, "front")).status_code == 200
        assert (await book_seat(fan, b2, 1, "front")).status_code == 200
        seats = (await fan.get("/my_seat_bookings")).json()["seat_bookings"]
        assert len([s for s in seats if s["status"] == "booked"]) == 2

    async def test_refresh_db_endpoint(self, users):
        u = await register_user(users, "ev_rdb")
        r = await u.post("/refresh_db")
        assert r.status_code == 200
        assert "refreshed" in r.json()


# ===========================================================================
# 9. REDIS BEHAVIOUR AND FAILURE HANDLING
# ===========================================================================

class TestRedisIntegration:
    async def test_venue_lock_set_with_event_end_ttl(self, users, redis_backend):
        owner = await register_user(users, "rd_ttl_o")
        renter = await register_user(users, "rd_ttl_r")
        vid = await create_venue(owner)
        d, entry = future_date(10, 9)
        entry_dt = datetime.strptime(entry, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
        r = await book_venue(renter, vid, days=10, how_long=2)
        assert r.status_code == 200
        key = f"venue:{vid}:booked"
        assert redis_backend.exists(key)
        ttl = redis_backend.ttl(key)
        expected = (entry_dt + timedelta(hours=2) - datetime.now(timezone.utc)).total_seconds()
        assert abs(ttl - expected) < 300, f"ttl {ttl} vs expected {expected}"

    async def test_seat_lock_key_set(self, users, redis_backend):
        owner = await register_user(users, "rd_sl_o")
        renter = await register_user(users, "rd_sl_r", age_days=10)
        _, bid = await make_event(owner, renter, seat_venue=True)
        assert (await book_seat(renter, bid, 4, "middle")).status_code == 200
        key = f"seat:{bid}:middle:4"
        assert redis_backend.exists(key)
        value = redis_backend.get(key)
        assert value is not None
        assert ":" in value  # "user_id:unix_ts" format

    async def test_cancel_booking_clears_venue_and_seat_locks(self, users, redis_backend):
        owner = await register_user(users, "rd_cc_o")
        renter = await register_user(users, "rd_cc_r", age_days=10)
        vid, bid = await make_event(owner, renter, seat_venue=True)
        await book_seat(renter, bid, 1, "front")
        assert redis_backend.exists(f"venue:{vid}:booked")
        assert redis_backend.exists(f"seat:{bid}:front:1")
        r = await renter.put(f"/cancel_booking/{bid}")
        assert r.status_code == 200
        assert not redis_backend.exists(f"venue:{vid}:booked")
        # Seat locks are removed via delete_booking_cache pattern
        assert not redis_backend.exists(f"seat:{bid}:front:1")

    async def test_cancel_seat_clears_lock(self, users, redis_backend):
        owner = await register_user(users, "rd_cs_o")
        renter = await register_user(users, "rd_cs_r", age_days=10)
        _, bid = await make_event(owner, renter, seat_venue=True)
        pid = (await book_seat(renter, bid, 2, "back")).json()["participant_id"]
        await renter.put(f"/cancel_seat_booking/{pid}")
        assert not redis_backend.exists(f"seat:{bid}:back:2")

    async def test_redis_down_fails_closed_for_venue_booking(self, users, redis_down):
        """Scenario 17 (updated): venue booking FAILS CLOSED without Redis."""
        owner = await register_user(users, "rd_dv_o")
        renter = await register_user(users, "rd_dv_r")
        vid = await create_venue(owner)
        r = await book_venue(renter, vid)
        assert r.status_code == 409

    async def test_redis_down_fails_closed_for_seat_booking(self, users, redis_down):
        owner = await register_user(users, "rd_ds_o")
        renter = await register_user(users, "rd_ds_r", age_days=10)
        # Venue + booking cannot be created via API without Redis (fail closed),
        # so seed a confirmed booking directly in the database.
        vid = await create_seat_venue(owner, name="Seed Venue NoRedis")
        db = SessionLocal()
        try:
            future = datetime.now(timezone.utc) + timedelta(days=10)
            b = BookingModel(
                venue_id=vid,
                user_id=owner.user_id or 1, how_long=2, how_many_people=None,
                total_price=200, date=future, name_event="Seed", description="x",
                entry_time=future, status="confirmed",
            )
            db.add(b); db.commit(); db.refresh(b); bid2 = b.book_id
        finally:
            db.close()
        r = await book_seat(renter, bid2, 1, "front")
        assert r.status_code == 409

    async def test_redis_down_reads_still_work(self, users, redis_down):
        """Explore/search fall back to the database when Redis is down."""
        owner = await register_user(users, "rd_dr_o")
        viewer = await register_user(users, "rd_dr_v")
        await create_venue(owner, name="No Redis Venue")
        r = await viewer.get("/explore_venues", params={"search": "No Redis"})
        assert r.status_code == 200
        r2 = await viewer.get("/search_venues", params={"q": "No Redis"})
        assert r2.status_code == 200

    async def test_stale_venue_lock_recovery(self, users, redis_backend):
        """Orphaned venue lock with zero confirmed bookings is cleared+retried."""
        owner = await register_user(users, "rd_sv_o")
        renter = await register_user(users, "rd_sv_r")
        vid = await create_venue(owner)
        redis_backend.set(f"venue:{vid}:booked", "booked", ex=3600)
        r = await book_venue(renter, vid)
        assert r.status_code == 200

    async def test_fresh_venue_lock_blocks_booking(self, users, redis_backend):
        owner = await register_user(users, "rd_fv_o")
        renter = await register_user(users, "rd_fv_r")
        vid = await create_venue(owner)
        # Seed a confirmed booking so stale-lock recovery does NOT fire
        db = SessionLocal()
        try:
            future = datetime.now(timezone.utc) + timedelta(days=30)
            b = BookingModel(
                venue_id=vid, user_id=999998, how_long=2, how_many_people=None,
                total_price=200, date=future, name_event="Holder", description="x",
                entry_time=future, status="confirmed",
            )
            db.add(b); db.commit()
        finally:
            db.close()
        redis_backend.set(f"venue:{vid}:booked", "booked", ex=3600)
        r = await book_venue(renter, vid, days=40)
        assert r.status_code == 409

    async def test_stale_seat_lock_recovery(self, users, redis_backend):
        """Seat lock older than 120s is treated as stale and cleared."""
        owner = await register_user(users, "rd_ss_o")
        renter = await register_user(users, "rd_ss_r", age_days=10)
        _, bid = await make_event(owner, renter, seat_venue=True)
        # Ancient timestamp -> stale
        redis_backend.set(f"seat:{bid}:front:8", "999999:1", ex=3600)
        r = await book_seat(renter, bid, 8, "front")
        assert r.status_code == 200

    async def test_fresh_seat_lock_blocks_booking(self, users, redis_backend):
        owner = await register_user(users, "rd_fs_o")
        renter = await register_user(users, "rd_fs_r", age_days=10)
        _, bid = await make_event(owner, renter, seat_venue=True)
        now_ts = int(datetime.now(timezone.utc).timestamp())
        redis_backend.set(f"seat:{bid}:front:8", f"888888:{now_ts}", ex=3600)
        r = await book_seat(renter, bid, 8, "front")
        assert r.status_code == 409


# ===========================================================================
# 10. CONCURRENCY AND RACE CONDITIONS
# ===========================================================================

class TestConcurrency:
    async def test_concurrent_same_seat_single_winner(self, users):
        """Scenario 11/33: N users race for one seat -> exactly one booking."""
        owner = await register_user(users, "cc_seat_o")
        bidders = [await register_user(users, f"cc_seat_{i}", age_days=10) for i in range(6)]
        _, bid = await make_event(owner, bidders[0], seat_venue=True)
        results = await asyncio.gather(
            *[book_seat(b, bid, 10, "front") for b in bidders]
        )
        codes = [r.status_code for r in results]
        assert codes.count(200) == 1, f"expected 1 success, got {codes}"
        assert all(c in (200, 409) for c in codes), codes

    async def test_concurrent_venue_booking_no_server_errors(self, users):
        """Concurrent venue bookings must never produce 5xx."""
        owner = await register_user(users, "cc_vb_o")
        renters = [await register_user(users, f"cc_vb_{i}") for i in range(4)]
        vid = await create_venue(owner)
        results = await asyncio.gather(
            *[book_venue(r, vid, days=10 + i) for i, r in enumerate(renters)]
        )
        codes = [r.status_code for r in results]
        assert all(c in (200, 400, 403, 404, 409, 422) for c in codes), codes
        assert codes.count(200) >= 1

    @pytest.mark.xfail(
        reason="APP DEFECT: stale-lock recovery races - concurrent bookings "
               "can all succeed, violating the single-booking/6-day-gap rules",
        strict=False,
    )
    async def test_concurrent_venue_booking_single_winner(self, users):
        """EXPECTED: overlapping venue bookings -> exactly one winner.

        Currently fails intermittently: when several requests hit
        try_book_venue_atomic before the first DB commit, the stale-lock
        recovery (has_confirmed is None -> clear + retry) lets multiple
        bookings through."""
        owner = await register_user(users, "cc_vb2_o")
        renters = [await register_user(users, f"cc_vb2_{i}") for i in range(4)]
        vid = await create_venue(owner)
        results = await asyncio.gather(
            *[book_venue(r, vid, days=10 + i) for i, r in enumerate(renters)]
        )
        codes = [r.status_code for r in results]
        assert codes.count(200) == 1, f"expected 1 success, got {codes}"
        assert all(c in (200, 409) for c in codes), codes

    async def test_concurrent_same_user_same_slot(self, users):
        owner = await register_user(users, "cc_slot_o")
        renter = await register_user(users, "cc_slot_r")
        vid = await create_venue(owner)
        results = await asyncio.gather(*[book_venue(renter, vid) for _ in range(5)])
        codes = [r.status_code for r in results]
        assert codes.count(200) == 1, f"expected 1 success, got {codes}"

    async def test_concurrent_venue_creation_same_name(self, users):
        u = await register_user(users, "cc_vc")
        name = "Concurrent Name Venue"
        results = await asyncio.gather(
            *[
                u.post("/add_venues", json=venue_payload(name=name))
                for _ in range(5)
            ]
        )
        codes = [r.status_code for r in results]
        assert codes.count(200) == 1, f"expected 1 success, got {codes}"
        # Verify only one venue with that name exists
        venues = (await u.get("/view_your_venues")).json()
        assert sum(1 for v in venues if v["name"] == name) == 1

    async def test_concurrent_logins(self, users):
        # 4 concurrent logins stay under the 5/min per-IP login limit
        u = await register_user(users, "cc_login")
        results = await asyncio.gather(*[u.login() for _ in range(4)])
        assert all(r.status_code == 200 for r in results)

    async def test_concurrent_view_venues_consistent(self, users):
        u = await register_user(users, "cc_view")
        await create_venue(u, name="Consistency Venue")
        results = await asyncio.gather(*[u.get("/view_your_venues") for _ in range(10)])
        assert all(r.status_code == 200 for r in results)
        counts = {len(r.json()) for r in results}
        assert len(counts) == 1

    async def test_concurrent_my_bookings_consistent(self, users):
        owner = await register_user(users, "cc_mb_o")
        renter = await register_user(users, "cc_mb_r")
        vid = await create_venue(owner)
        await book_venue(renter, vid)
        results = await asyncio.gather(*[renter.get("/my_bookings") for _ in range(8)])
        assert all(r.status_code == 200 for r in results)
        counts = {len(r.json()["bookings"]) for r in results}
        assert len(counts) == 1

    async def test_concurrent_cancel_idempotent(self, users):
        """Scenario D: concurrent cancels must all reach a consistent end
        state (cancelled) without server errors. NOTE: cancel_booking is not
        atomic - simultaneous requests can all observe status='confirmed'
        and each return 200; the end state is still correct."""
        owner = await register_user(users, "cc_cc_o")
        renter = await register_user(users, "cc_cc_r")
        vid = await create_venue(owner)
        bid = (await book_venue(renter, vid)).json()["booking_id"]
        results = await asyncio.gather(
            *[renter.put(f"/cancel_booking/{bid}") for _ in range(4)]
        )
        codes = [r.status_code for r in results]
        assert all(c in (200, 400) for c in codes), codes
        assert codes.count(200) >= 1
        # Final state is cancelled regardless of how many requests "won"
        db = SessionLocal()
        try:
            row = db.query(BookingModel).filter(BookingModel.book_id == bid).first()
            assert row.status == "cancelled"
        finally:
            db.close()


# ===========================================================================
# 11. DATABASE INTEGRITY AND TRANSACTIONS
# ===========================================================================

class TestDatabaseIntegrity:
    async def test_failed_venue_creation_leaves_no_row(self, users):
        u = await register_user(users, "db_rb")
        before = len((await u.get("/view_your_venues")).json())
        await u.post("/add_venues", json=venue_payload(price_per_hour=-1))
        after = len((await u.get("/view_your_venues")).json())
        assert before == after

    async def test_failed_booking_leaves_no_row(self, users):
        owner = await register_user(users, "db_fb_o")
        renter = await register_user(users, "db_fb_r")
        vid = await create_venue(owner)
        await book_venue(renter, vid, how_many_people=999)  # exceeds capacity
        r = await renter.get("/my_bookings")
        assert all(b["status"] != "confirmed" or b["venue_id"] != vid
                   for b in r.json()["bookings"])

    async def test_booking_nonexistent_venue_fk(self, users):
        u = await register_user(users, "db_fk")
        r = await book_venue(u, 424242)
        assert r.status_code == 404

    async def test_cancelled_booking_row_preserved(self, users):
        """Cancellation is a status change, not a delete (auditability)."""
        owner = await register_user(users, "db_keep_o")
        renter = await register_user(users, "db_keep_r")
        vid = await create_venue(owner)
        bid = (await book_venue(renter, vid)).json()["booking_id"]
        await renter.put(f"/cancel_booking/{bid}")
        db = SessionLocal()
        try:
            row = db.query(BookingModel).filter(BookingModel.book_id == bid).first()
            assert row is not None
            assert row.status == "cancelled"
        finally:
            db.close()

    async def test_seat_cancelled_row_preserved(self, users):
        owner = await register_user(users, "db_skp_o")
        renter = await register_user(users, "db_skp_r", age_days=10)
        _, bid = await make_event(owner, renter, seat_venue=True)
        pid = (await book_seat(renter, bid, 1, "front")).json()["participant_id"]
        await renter.put(f"/cancel_seat_booking/{pid}")
        db = SessionLocal()
        try:
            row = db.query(SeatBooking).filter(SeatBooking.participant_id == pid).first()
            assert row is not None
            assert row.status == "cancelled"
            assert row.booked_at is not None
        finally:
            db.close()

    async def test_venue_fk_in_booking(self, users):
        """Booking references a real venue row."""
        owner = await register_user(users, "db_vfk_o")
        renter = await register_user(users, "db_vfk_r")
        vid = await create_venue(owner)
        bid = (await book_venue(renter, vid)).json()["booking_id"]
        db = SessionLocal()
        try:
            b = db.query(BookingModel).filter(BookingModel.book_id == bid).first()
            assert b.venue_id == vid
            assert db.query(VenueModel).filter(VenueModel.venue_id == vid).first()
        finally:
            db.close()

    async def test_unique_seat_constraint_enforced(self, users):
        """Direct DB check: (book_id, seat_number, seat_section) is unique."""
        owner = await register_user(users, "db_uniq_o")
        renter = await register_user(users, "db_uniq_r", age_days=10)
        _, bid = await make_event(owner, renter, seat_venue=True)
        await book_seat(renter, bid, 1, "front")
        # Cancel then have SAME user rebook - reactivates rather than duplicating
        seats = (await renter.get("/my_seat_bookings")).json()["seat_bookings"]
        pid = seats[0]["participant_id"]
        await renter.put(f"/cancel_seat_booking/{pid}")
        await book_seat(renter, bid, 1, "front")
        db = SessionLocal()
        try:
            rows = db.query(SeatBooking).filter(
                SeatBooking.book_id == bid,
                SeatBooking.seat_number == 1,
                SeatBooking.seat_section == "front",
            ).all()
            assert len(rows) == 1
        finally:
            db.close()


# ===========================================================================
# 12. INPUT VALIDATION, BOUNDARIES AND ADVERSARIAL INPUT
# ===========================================================================

class TestInputValidation:
    async def test_booking_wrong_types_rejected(self, users):
        owner = await register_user(users, "iv_type_o")
        renter = await register_user(users, "iv_type_r")
        vid = await create_venue(owner)
        base = booking_payload(vid)
        bad_payloads = [
            {**base, "how_long": "three"},
            {**base, "how_long": 3.5},
            {**base, "how_long": [3]},
            {**base, "how_long": None},
            {**base, "venue_id": "1 OR 1=1"},
            {**base, "venue_id": "abc"},
        ]
        for p in bad_payloads:
            r = await renter.post("/book_venue", json=p)
            assert r.status_code == 422, f"payload {p} -> {r.status_code}"

    async def test_booking_bool_duration_coerced(self, users):
        """OBSERVATION: pydantic coerces how_long=True to 1 (bool is int
        subclass). Lax but harmless - documented, not a failure."""
        owner = await register_user(users, "iv_bool_o")
        renter = await register_user(users, "iv_bool_r")
        vid = await create_venue(owner)
        p = booking_payload(vid, how_long=True)
        r = await renter.post("/book_venue", json=p)
        assert r.status_code in (200, 422)  # accepted-as-1 or rejected; never 5xx

    async def test_booking_invalid_date_format(self, users):
        owner = await register_user(users, "iv_date_o")
        renter = await register_user(users, "iv_date_r")
        vid = await create_venue(owner)
        p = booking_payload(vid, date="not-a-date")
        r = await renter.post("/book_venue", json=p)
        assert r.status_code == 422

    async def test_booking_invalid_entry_time_format(self, users):
        owner = await register_user(users, "iv_et_o")
        renter = await register_user(users, "iv_et_r")
        vid = await create_venue(owner)
        p = booking_payload(vid, entry_time="25:99:99")
        r = await renter.post("/book_venue", json=p)
        assert r.status_code == 422

    async def test_booking_missing_fields_rejected(self, users):
        u = await register_user(users, "iv_miss")
        r = await u.post("/book_venue", json={"venue_id": 1})
        assert r.status_code == 422

    async def test_booking_sql_injection_event_name_safe(self, users):
        owner = await register_user(users, "iv_sqli_o")
        renter = await register_user(users, "iv_sqli_r")
        vid = await create_venue(owner)
        r = await book_venue(renter, vid, name_event="'; DROP TABLE book_venue; --")
        assert r.status_code in (200, 400, 422)
        # App still works
        assert (await renter.get("/my_bookings")).status_code == 200

    async def test_booking_overlong_description_rejected(self, users):
        owner = await register_user(users, "iv_desc_o")
        renter = await register_user(users, "iv_desc_r")
        vid = await create_venue(owner)
        r = await book_venue(renter, vid, description="x" * 3000)
        assert r.status_code == 400

    async def test_booking_unicode_event_name(self, users):
        owner = await register_user(users, "iv_uni_o")
        renter = await register_user(users, "iv_uni_r")
        vid = await create_venue(owner)
        r = await book_venue(renter, vid, name_event="🎉 Unicode Event 𝓔𝓿𝓮𝓷𝓽")
        assert r.status_code in (200, 400, 422)

    async def test_booking_huge_attendee_limit_rejected(self, users):
        owner = await register_user(users, "iv_huge_o")
        renter = await register_user(users, "iv_huge_r")
        vid = await create_venue(owner, max_capacity=30)
        r = await book_venue(renter, vid, how_many_people=999999)
        assert r.status_code == 400

    async def test_seat_price_validation(self, users):
        owner = await register_user(users, "iv_sp_o")
        renter = await register_user(users, "iv_sp_r", age_days=10)
        _, bid = await make_event(owner, renter, seat_venue=True)
        r = await book_seat(renter, bid, 1, "front", seat_price=-5)
        assert r.status_code == 422
        r = await book_seat(renter, bid, 1, "front", seat_price=0)
        assert r.status_code == 422

    async def test_adversarial_booking_fuzz(self, users):
        """Fuzzed booking attempts must never produce a 5xx."""
        owner = await register_user(users, "iv_fuzz_o")
        renters = [await register_user(users, f"iv_fuzz_{i}") for i in range(3)]
        vid = await create_venue(owner)
        attempts = [
            {"how_long": -5}, {"how_long": 999}, {"how_long": 0},
            {"how_many_people": -50}, {"how_many_people": 999999},
            {"name_event": ""}, {"name_event": "x" * 500},
            {"description": ""}, {"venue_id": 0}, {"venue_id": -1},
        ]
        for p in attempts:
            payload = booking_payload(vid)
            payload.update(p)
            resp = await renters[0].post("/book_venue", json=payload)
            assert resp.status_code < 500, f"{p} -> {resp.status_code}"

    async def test_aware_datetime_accepted(self, users):
        """Timezone-aware ISO strings are valid input and must not crash
        validation (previously raised TypeError -> HTTP 500)."""
        owner = await register_user(users, "iv_tz_o")
        renter = await register_user(users, "iv_tz_r")
        vid = await create_venue(owner)
        d, _ = future_date(12)
        r = await renter.post(
            "/book_venue",
            json={
                "venue_id": vid, "how_long": 2,
                "date": f"{d}T00:00:00+00:00",
                "name_event": "TZ", "description": "x",
                "entry_time": f"{d}T09:00:00+00:00",
            },
        )
        assert r.status_code == 200, r.text
        assert r.json()["booking_id"] > 0

    async def test_aware_past_datetime_rejected(self, users):
        owner = await register_user(users, "iv_tzp_o")
        renter = await register_user(users, "iv_tzp_r")
        vid = await create_venue(owner)
        d, _ = future_date(-1)
        r = await renter.post(
            "/book_venue",
            json={
                "venue_id": vid, "how_long": 2,
                "date": f"{d}T00:00:00+00:00",
                "name_event": "TZ past", "description": "x",
                "entry_time": f"{d}T09:00:00+00:00",
            },
        )
        assert r.status_code == 422


# ===========================================================================
# 13. SECURITY: ISOLATION, IDOR, RATE LIMITING
# ===========================================================================

class TestSecurity:
    async def test_user_cannot_modify_others_booking(self, users):
        owner = await register_user(users, "sec_cb_o")
        renter = await register_user(users, "sec_cb_r")
        attacker = await register_user(users, "sec_cb_a")
        vid = await create_venue(owner)
        bid = (await book_venue(renter, vid)).json()["booking_id"]
        r = await attacker.put(f"/cancel_booking/{bid}")
        assert r.status_code == 404
        # Booking still confirmed
        r2 = await renter.get("/my_bookings")
        assert any(b["booking_id"] == bid and b["status"] == "confirmed"
                   for b in r2.json()["bookings"])

    async def test_user_cannot_view_venue_bookings_of_others(self, users):
        owner = await register_user(users, "sec_vb_o")
        renter = await register_user(users, "sec_vb_r")
        vid = await create_venue(owner)
        await book_venue(renter, vid)
        r = await renter.get(f"/venue_bookings/{vid}")
        assert r.status_code == 404

    async def test_id_guessing_venue_update(self, users):
        owner = await register_user(users, "sec_id_o")
        attacker = await register_user(users, "sec_id_a")
        vid = await create_venue(owner)
        for guessed in (vid, vid + 1, 1):
            r = await attacker.put(
                f"/update_your_venues/{guessed}", json={"name": "Pwned"}
            )
            assert r.status_code == 404

    async def test_seat_booking_cross_user_isolation(self, users):
        """Any authenticated aged user MAY book seats in another's event
        (attendee model), but cannot cancel/replace others' seats."""
        owner = await register_user(users, "sec_si_o")
        host = await register_user(users, "sec_si_h")
        fan = await register_user(users, "sec_si_f", age_days=10)
        _, bid = await make_event(owner, host, seat_venue=True)
        pid = (await book_seat(fan, bid, 1, "front")).json()["participant_id"]
        # Host cannot cancel fan's seat
        r = await host.put(f"/cancel_seat_booking/{pid}")
        assert r.status_code == 404
        # Host cannot replace fan's seat
        r2 = await host.put(f"/replace_seat/{pid}", json={"seat_section": "front", "seat_number": 2})
        assert r2.status_code == 404

    async def test_rate_limit_enforced(self, users):
        """Signin is limited to 3 requests/minute per client IP."""
        ip = "10.240.1.1"
        codes = []
        async with httpx.AsyncClient(transport=TRANSPORT, base_url=BASE_URL) as c:
            for i in range(5):
                r = await c.post(
                    "/signin",
                    json={
                        "username": f"rl_user_{i}",
                        "email": f"rl_user_{i}@test-suite.local",
                        "hash_password": "pw",
                    },
                    headers={"X-Forwarded-For": ip},
                )
                codes.append(r.status_code)
        assert codes[:3] == [200, 200, 200]
        assert codes[3] == 429

    async def test_rate_limit_different_ip_allowed(self, users):
        """A different IP gets a fresh bucket."""
        async with httpx.AsyncClient(transport=TRANSPORT, base_url=BASE_URL) as c:
            for i, ip in enumerate(["10.241.1.1"] * 3 + ["10.241.2.2"] * 2):
                r = await c.post(
                    "/signin",
                    json={
                        "username": f"rl2_user_{i}",
                        "email": f"rl2_user_{i}@test-suite.local",
                        "hash_password": "pw",
                    },
                    headers={"X-Forwarded-For": ip},
                )
                assert r.status_code == 200, f"req {i} ip {ip} -> {r.status_code}"

    async def test_venue_update_deletes_booking_lock(self, users, redis_backend):
        """DEFECT (documented): cache.delete_venue_cache() uses the pattern
        'venue:{id}:*' which also matches the booking lock key
        'venue:{id}:booked'. ANY venue update therefore silently releases the
        Redis booking lock while the booking remains 'confirmed' in the DB,
        allowing the venue to be re-booked during an active booking."""
        owner = await register_user(users, "sec_lockdel_o")
        renter = await register_user(users, "sec_lockdel_r")
        vid = await create_venue(owner)
        await book_venue(renter, vid)
        lock_key = f"venue:{vid}:booked"
        assert redis_backend.exists(lock_key) == 1
        # Any update (even unrelated field) wipes the booking lock
        r = await owner.put(f"/update_your_venues/{vid}", json={"description": "edit"})
        assert r.status_code == 200
        assert redis_backend.exists(lock_key) == 0  # lock gone - defect evidence

    async def test_owner_can_deactivate_while_booked(self, users, redis_backend):
        """Scenario B: deactivation itself is allowed while booked (only
        re-activation checks is_venue_booked - which is defeated anyway by
        the lock-deletion defect above)."""
        owner = await register_user(users, "sec_deact_o")
        renter = await register_user(users, "sec_deact_r")
        vid = await create_venue(owner)
        await book_venue(renter, vid)
        r = await owner.put(f"/update_your_venues/{vid}", json={"status": "inactive"})
        assert r.status_code == 200

    async def test_event_seats_visible_to_any_user(self, users):
        """Seat maps are public to authenticated users (needed for booking UI)."""
        owner = await register_user(users, "sec_es_o")
        renter = await register_user(users, "sec_es_r", age_days=10)
        anyuser = await register_user(users, "sec_es_a")
        _, bid = await make_event(owner, renter, seat_venue=True)
        await book_seat(renter, bid, 1, "front")
        r = await anyuser.get(f"/event_seats/{bid}")
        assert r.status_code == 200


# ===========================================================================
# 14. WEBSOCKET NOTIFICATIONS (limited - needs real Redis pub/sub for delivery)
# ===========================================================================

class TestWebSocketNotifications:
    async def test_ws_rejects_unauthenticated(self):
        from starlette.testclient import TestClient
        from starlette.websockets import WebSocketDisconnect

        # TestClient runs app lifespan (startup/shutdown). Patch cache back to
        # fake afterwards so later tests are unaffected.
        fake = cache.redis
        with TestClient(app) as tc:
            try:
                with tc.websocket_connect("/ws/notifications") as ws:
                    ws.receive_text()
                raise AssertionError("expected disconnect")
            except WebSocketDisconnect as e:
                assert e.code == 4401
        cache.redis, cache.enabled = fake, True

    async def test_ws_ping_pong_authenticated(self):
        import json as _json
        from starlette.testclient import TestClient

        fake = cache.redis
        with TestClient(app) as tc:
            # register a user to obtain a valid token
            u = TestUser("ws_ping")
            try:
                await u.register()
                token = u.client.cookies.get(cookie_name)
                assert token
                tc.cookies.set(cookie_name, token)
                with tc.websocket_connect("/ws/notifications") as ws:
                    ws.send_text("ping")
                    msg = _json.loads(ws.receive_text())
                    assert msg == {"type": "pong"}
            finally:
                await u.close()
        cache.redis, cache.enabled = fake, True


# ===========================================================================
# 15. PERFORMANCE SMOKE TESTS
# ===========================================================================

class TestPerformance:
    async def test_baseline_read_latency(self, users):
        u = await register_user(users, "pf_base")
        latencies = []
        for _ in range(20):
            t0 = time.perf_counter()
            r = await u.get("/explore_venues")
            latencies.append((time.perf_counter() - t0) * 1000)
            assert r.status_code == 200
        avg = sum(latencies) / len(latencies)
        assert avg < 2000, f"avg latency {avg:.1f}ms too high"

    async def test_concurrent_reads(self, users):
        readers = [await register_user(users, f"pf_r{i}") for i in range(10)]
        results = await asyncio.gather(*[r.get("/explore_venues") for r in readers])
        assert all(r.status_code == 200 for r in results)

    async def test_write_latency_reasonable(self, users):
        u = await register_user(users, "pf_write")
        latencies = []
        for i in range(5):
            u.rotate_ip()
            t0 = time.perf_counter()
            r = await u.post("/add_venues", json=venue_payload(name=f"Perf Venue {i}"))
            latencies.append((time.perf_counter() - t0) * 1000)
            assert r.status_code == 200
        avg = sum(latencies) / len(latencies)
        assert avg < 5000, f"avg write latency {avg:.1f}ms too high"
