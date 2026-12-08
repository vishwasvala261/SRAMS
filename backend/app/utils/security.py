"""Password hashing and ID-token helpers. The plaintext password never leaves this module."""

import secrets
from typing import Set

from werkzeug.security import check_password_hash, generate_password_hash

# Unambiguous alphabet (no 0/O, 1/I/L) for human-readable Administration IDs.
_ID_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


def hash_password(password: str, method: str = "scrypt") -> str:
    """Return a salted, slow hash (scrypt by default). Plaintext is not retained."""
    return generate_password_hash(password, method=method)


def verify_password(password_hash: str, password: str) -> bool:
    return check_password_hash(password_hash, password)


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
