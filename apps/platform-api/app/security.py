"""Password hashing, JWT issuing and login throttling."""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import threading
import time
from datetime import datetime, timedelta, timezone

import jwt

from .config import Settings

ALGORITHM = "HS256"
_HASH_SCHEME = "pbkdf2_sha256"


def hash_password(password: str, iterations: int = 600_000) -> str:
    """Hash a password with PBKDF2-HMAC-SHA256 and a random 16-byte salt."""

    if not password:
        raise ValueError("password must not be empty")
    if iterations < 100_000:
        raise ValueError("iterations must be at least 100000")

    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return "${}${}${}${}".format(
        _HASH_SCHEME,
        iterations,
        base64.b64encode(salt).decode("ascii"),
        base64.b64encode(digest).decode("ascii"),
    )


def verify_password(password: str, encoded: str) -> bool:
    """Constant-time verification of an encoded PBKDF2 password hash."""

    try:
        scheme, iterations_text, salt_text, digest_text = encoded.split("$")[1:]
        if scheme != _HASH_SCHEME:
            return False
        iterations = int(iterations_text)
        salt = base64.b64decode(salt_text)
        expected = base64.b64decode(digest_text)
    except (ValueError, IndexError):
        return False

    candidate = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return hmac.compare_digest(candidate, expected)


def create_access_token(settings: Settings, username: str, role: str) -> tuple[str, int]:
    """Return a signed JWT and its lifetime in seconds."""

    now = datetime.now(timezone.utc)
    expires = now + timedelta(minutes=settings.token_ttl_minutes)
    payload = {
        "sub": username,
        "jti": secrets.token_hex(16),
        "role": role,
        "iat": now,
        "exp": expires,
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
    }
    token = jwt.encode(payload, settings.jwt_secret, algorithm=ALGORITHM)
    return token, settings.token_ttl_minutes * 60


def decode_access_token(settings: Settings, token: str) -> dict:
    """Decode and validate a token. Raises ``jwt.PyJWTError`` on failure."""

    return jwt.decode(
        token,
        settings.jwt_secret,
        algorithms=[ALGORITHM],
        audience=settings.jwt_audience,
        issuer=settings.jwt_issuer,
        options={"require": ["sub", "exp", "iat"]},
    )


class LoginThrottle:
    """In-memory failure counter per username + client address.

    A single-worker local deployment does not need a shared store. If the API
    is ever scaled horizontally this must move to Redis or the database.
    """

    def __init__(self, max_failures: int, window_seconds: int) -> None:
        self._max_failures = max_failures
        self._window_seconds = window_seconds
        self._failures: dict[tuple[str, str], list[float]] = {}
        self._lock = threading.Lock()

    def _prune(self, key: tuple[str, str], now: float) -> list[float]:
        cutoff = now - self._window_seconds
        recent = [stamp for stamp in self._failures.get(key, []) if stamp > cutoff]
        if recent:
            self._failures[key] = recent
        else:
            self._failures.pop(key, None)
        return recent

    def is_blocked(self, key: tuple[str, str]) -> bool:
        with self._lock:
            return len(self._prune(key, time.monotonic())) >= self._max_failures

    def retry_after(self, key: tuple[str, str]) -> int:
        with self._lock:
            recent = self._prune(key, time.monotonic())
            if not recent:
                return 0
            elapsed = time.monotonic() - recent[0]
            return max(1, int(self._window_seconds - elapsed) + 1)

    def record_failure(self, key: tuple[str, str]) -> None:
        with self._lock:
            now = time.monotonic()
            self._failures.setdefault(key, []).append(now)
            self._prune(key, now)

    def clear(self, key: tuple[str, str]) -> None:
        with self._lock:
            self._failures.pop(key, None)
