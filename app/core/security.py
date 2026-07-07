"""Password hashing and JSON Web Token helpers.

Passwords are hashed with bcrypt via ``passlib``. Access tokens are signed
with HMAC-SHA256 using ``python-jose``. Both concerns are isolated here so the
rest of the application never touches raw cryptographic primitives.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import get_settings

settings = get_settings()

# bcrypt has a hard 72-byte input limit; passlib handles truncation warnings.
_pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(plain_password: str) -> str:
    """Return a salted bcrypt hash for ``plain_password``."""

    return _pwd_context.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Constant-time verification of a plaintext password against its hash."""

    try:
        return _pwd_context.verify(plain_password, hashed_password)
    except ValueError:
        # Raised when the stored hash is malformed; treat as a failed match.
        return False


def create_access_token(
    subject: str | int,
    *,
    expires_minutes: int | None = None,
    extra_claims: dict[str, Any] | None = None,
) -> str:
    """Create a signed JWT whose ``sub`` claim identifies the user.

    Parameters
    ----------
    subject:
        The user identifier stored in the ``sub`` claim.
    expires_minutes:
        Override for the token lifetime; falls back to the configured default.
    extra_claims:
        Additional claims merged into the payload (e.g. token type).
    """

    now = datetime.now(timezone.utc)
    expire = now + timedelta(
        minutes=expires_minutes
        if expires_minutes is not None
        else settings.access_token_expire_minutes
    )
    payload: dict[str, Any] = {
        "sub": str(subject),
        "iat": int(now.timestamp()),
        "exp": expire,
        "type": "access",
    }
    if extra_claims:
        payload.update(extra_claims)

    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict[str, Any] | None:
    """Decode and validate a JWT. Returns the claims dict or ``None`` if the
    token is expired, tampered with, or otherwise invalid."""

    try:
        return jwt.decode(
            token, settings.jwt_secret, algorithms=[settings.jwt_algorithm]
        )
    except JWTError:
        return None
