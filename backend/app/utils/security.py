"""Password hashing, constant-time verification, and cryptographic token helpers."""

import hashlib
import secrets
from typing import Optional, Set

from werkzeug.security import check_password_hash, generate_password_hash

# Unambiguous alphabet (no 0/O, 1/I/L) for human-readable Administration IDs.
_ID_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"

# Precomputed dummy scrypt hash used when a Department ID does not exist so
# failed login timing does not reveal whether a Department ID is registered.
_DUMMY_PASSWORD_HASH = generate_password_hash(secrets.token_urlsafe(24), method="scrypt")


def hash_password(password: str, method: str = "scrypt") -> str:
    """Return a salted, slow hash (scrypt by default). Plaintext is not retained."""
    return generate_password_hash(password, method=method)


def verify_password(password_hash: str, password: str) -> bool:
    return check_password_hash(password_hash, password)


def verify_password_constant_time(password_hash: Optional[str], password: str) -> bool:
    """
    Verify `password` against `password_hash`, executing a full scrypt work factor
    even when `password_hash` is None so callers cannot enumerate valid IDs via timing.
    """
    target_hash = password_hash if password_hash else _DUMMY_PASSWORD_HASH
    matched = check_password_hash(target_hash, password)
    return bool(password_hash) and matched


def generate_session_token() -> str:
    """256-bit URL-safe random session token stored only in the signed HTTP-only cookie."""
    return secrets.token_urlsafe(32)


def hash_session_token(raw_token: str) -> str:
    """SHA-256 hex digest persisted in `admin_sessions.session_token_hash`."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_csrf_token() -> str:
    """256-bit CSRF token paired with an authenticated server-side session."""
    return secrets.token_hex(32)


def random_administration_id(length: int = 8) -> str:
    """Cryptographically random ID such as ADM-7KQ2M9XT (uniqueness enforced by DB constraint)."""
    token = "".join(secrets.choice(_ID_ALPHABET) for _ in range(length))
    return f"ADM-{token}"


def generate_unique_administration_ids(count: int, taken: Set[str]) -> list:
    """Generate `count` distinct IDs, none present in `taken`."""
    ids: list = []
    while len(ids) < count:
        candidate = random_administration_id()
        if candidate not in taken and candidate not in ids:
            ids.append(candidate)
    return ids
