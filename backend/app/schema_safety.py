"""Shared guard for implicit schema creation paths."""

import os


def schema_bootstrap_enabled() -> bool:
    """Return whether implicit schema creation is enabled (legacy default is enabled)."""
    value = os.environ.get("SRAMS_AUTO_SCHEMA_BOOTSTRAP", "1").strip().lower()
    return value not in {"0", "false", "no"}


def require_schema_bootstrap_enabled(operation: str) -> None:
    """Block schema creation when the operator has disabled automatic bootstrap."""
    if not schema_bootstrap_enabled():
        raise RuntimeError(
            f"{operation} is blocked because SRAMS_AUTO_SCHEMA_BOOTSTRAP is disabled. "
            "Use a separately reviewed, explicit migration procedure or enable bootstrap "
            "only for an isolated development database."
        )
