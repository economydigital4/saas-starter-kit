"""Small pure helpers shared by the service layer."""

from __future__ import annotations

import re
import secrets

_SLUG_STRIP = re.compile(r"[^a-z0-9]+")


def slugify(value: str) -> str:
    """Convert a display name into a URL-safe slug.

    ``"Acme, Inc."`` -> ``"acme-inc"``. Empty results fall back to ``"org"``
    so a slug is always non-empty before uniqueness suffixing.
    """

    slug = _SLUG_STRIP.sub("-", value.strip().lower()).strip("-")
    return slug or "org"


def random_token(n_bytes: int = 24) -> str:
    """Return a URL-safe, cryptographically-strong opaque token."""

    return secrets.token_urlsafe(n_bytes)
