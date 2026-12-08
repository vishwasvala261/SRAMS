"""
Department ID generation (backend only).

Format:  {STATE CODE}{CITY CODE}{DDMM}{SERIAL}      e.g. MHPN071201

* STATE CODE  - two letters from a controlled LGD-code mapping (utils/state_codes.py).
* CITY CODE   - 1st and 3rd letters of the canonical city name (see `city_code`).
* DDMM        - registration date in India (IST) taken from the server clock.
* SERIAL      - per-prefix counter row, locked and incremented inside the registration
                transaction. Min. two digits; grows past 99 instead of wrapping. The
                counter key has no year and rows are never reset, so a serial is never
                reused for the same prefix, even on the same DDMM in a later year.
"""

import re
import unicodedata
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models.department import DepartmentIdCounter
from ..utils.state_codes import state_abbreviation

IST = timezone(timedelta(hours=5, minutes=30))  # India has no DST; avoids a tzdata dependency.

# Generic words describing the *type* of body, removed to leave the city/town name.
_GENERIC_WORDS = {
    "municipal", "corporation", "council", "nagar", "panchayat", "cantonment", "board",
    "zilla", "parishad", "samiti", "city", "town", "mahanagara", "palike", "nagarpalika",
    "municipality", "metropolitan", "region", "development", "authority", "public",
    "works", "division", "urban", "the", "of", "and", "pwd", "district",
}
_PAREN = re.compile(r"\([^)]*\)")


class IdGenerationError(Exception):
    """Raised when an ID cannot be generated deterministically (e.g. unmapped state)."""


def _letters_only(text: str) -> str:
    folded = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^A-Z]", "", folded.upper())


def canonical_city_name(governing_body_name: str, district_name: str = "") -> str:
    """
    City/town name for the selected jurisdiction: the governing body name with
    body-type words and bracketed abbreviations removed
    ('Pune Municipal Corporation' -> 'Pune'). Falls back to the district name when
    nothing is left (e.g. a name made only of generic words).
    """
    def strip_generic(name: str) -> str:
        words = [w for w in re.split(r"[\s\-_/,.]+", _PAREN.sub(" ", name)) if w]
        kept = [w for w in words if w.lower() not in _GENERIC_WORDS]
        return " ".join(kept)

    primary = strip_generic(governing_body_name)
    if _letters_only(primary):
        return primary
    return strip_generic(district_name) or district_name


def city_code(city_name: str) -> str:
    """
    First and third letters of the city name (upper-case, letters only).
    Deterministic short-name rules:
      * 3+ letters : 1st + 3rd letter          (LUCKNOW -> LC)
      * 2 letters  : 1st + 2nd letter          (ED -> ED)
      * 1 letter   : that letter + 'X'         (A  -> AX)
      * 0 letters  : 'XX'
    """
    letters = _letters_only(city_name)
    if len(letters) >= 3:
        return letters[0] + letters[2]
    if len(letters) == 2:
        return letters
    if len(letters) == 1:
        return letters + "X"
    return "XX"


def registration_ddmm(now: Optional[datetime] = None) -> str:
    moment = now.astimezone(IST) if now else datetime.now(IST)
    return moment.strftime("%d%m")


def build_prefix(state_lgd_code: str, city_name: str, now: Optional[datetime] = None) -> str:
    abbreviation = state_abbreviation(state_lgd_code)
    if not abbreviation:
        raise IdGenerationError(f"No state code mapping for LGD state {state_lgd_code!r}")
    return f"{abbreviation}{city_code(city_name)}{registration_ddmm(now)}"


def format_serial(serial: int) -> str:
    return f"{serial:02d}"  # 01..99, then 100, 101, ... (never wraps)


def _upsert_increment_statement(session: Session, prefix: str):
    """Atomic 'insert 1, or add 1' on the counter row (also takes the row lock)."""
    dialect = session.get_bind().dialect.name
    if dialect == "mysql":
        from sqlalchemy.dialects.mysql import insert

        return insert(DepartmentIdCounter).values(prefix=prefix, last_serial=1).on_duplicate_key_update(
            last_serial=DepartmentIdCounter.last_serial + 1
        )
    if dialect == "sqlite":
        from sqlalchemy.dialects.sqlite import insert

        return insert(DepartmentIdCounter).values(prefix=prefix, last_serial=1).on_conflict_do_update(
            index_elements=["prefix"],
            set_={"last_serial": DepartmentIdCounter.last_serial + 1},
        )
    raise IdGenerationError(f"Unsupported database dialect: {dialect}")


def next_department_id(session: Session, prefix: str) -> str:
    """
    Reserve the next Department ID for `prefix`. Must be called inside the same
    transaction that inserts the department: the counter row stays locked until
    commit, concurrent registrations queue behind it, and a rollback releases the number.
    """
    session.execute(_upsert_increment_statement(session, prefix))
    serial = session.execute(
        select(DepartmentIdCounter.last_serial)
        .where(DepartmentIdCounter.prefix == prefix)
        .with_for_update()
    ).scalar_one()
    return f"{prefix}{format_serial(serial)}"
