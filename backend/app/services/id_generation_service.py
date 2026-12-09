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
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models.assignment import AssignmentIdCounter
from ..models.department import DepartmentIdCounter
from ..models.engineer import EngineerSequenceCounter
from ..models.inspection import InspectionIdCounter
from ..utils.state_codes import LGD_STATE_TO_ABBREVIATION, state_abbreviation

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


def next_engineer_sequence(session: Session, department_id: str) -> int:
    """
    Atomically reserve the next Civil Engineer sequence for a department.
    Must run inside the engineer-creation transaction: the counter row stays locked
    until commit (concurrent requests queue), and a rollback releases the number.
    """
    dialect = session.get_bind().dialect.name
    if dialect == "mysql":
        from sqlalchemy.dialects.mysql import insert

        stmt = insert(EngineerSequenceCounter).values(
            department_id=department_id, last_sequence=1
        ).on_duplicate_key_update(last_sequence=EngineerSequenceCounter.last_sequence + 1)
    elif dialect == "sqlite":
        from sqlalchemy.dialects.sqlite import insert

        stmt = insert(EngineerSequenceCounter).values(
            department_id=department_id, last_sequence=1
        ).on_conflict_do_update(
            index_elements=["department_id"],
            set_={"last_sequence": EngineerSequenceCounter.last_sequence + 1},
        )
    else:
        raise IdGenerationError(f"Unsupported database dialect: {dialect}")

    session.execute(stmt)
    return session.execute(
        select(EngineerSequenceCounter.last_sequence)
        .where(EngineerSequenceCounter.department_id == department_id)
        .with_for_update()
    ).scalar_one()


_VALID_STATE_ABBREVIATIONS = frozenset(LGD_STATE_TO_ABBREVIATION.values())


def resolve_state_abbreviation(state_code_or_lgd: str) -> str:
    """Resolve an LGD state code (or existing 2-letter ISO code) to an official 2-letter code."""
    raw = str(state_code_or_lgd or "").strip()
    mapped = state_abbreviation(raw)
    if mapped:
        return mapped
    upper = raw.upper()
    if upper in _VALID_STATE_ABBREVIATIONS:
        return upper
    raise IdGenerationError(f"No state code mapping for state {state_code_or_lgd!r}")


def district_code(district_name: str) -> str:
    """
    First and third alphabetic letters of the registered district name (uppercase).
    Examples: Gandhinagar -> GN, Pune -> PN, Surat -> SR.
    """
    return city_code(district_name)


def format_engineer_sequence(sequence: int) -> str:
    """Three-digit zero-padded department-wise creation sequence (001..999, then 1000+)."""
    if not isinstance(sequence, int) or sequence < 1:
        raise IdGenerationError(f"Invalid engineer sequence: {sequence!r}")
    return f"{sequence:03d}"


def build_engineer_id(
    state_code: str,
    district_name: str,
    sequence: int,
    joining_date: date,
    now: Optional[datetime] = None,
) -> str:
    """
    Build a Civil Engineer ID in the exact format:
      {YY}{STATE_CODE}CER{SEQUENCE}{DISTRICT_CODE}{DDMM}
    Example: 26GJCER001GN2711
    """
    if not isinstance(joining_date, date):
        raise IdGenerationError("joining_date must be a valid date")

    moment = now.astimezone(IST) if now else datetime.now(IST)
    yy = moment.strftime("%y")
    st_code = resolve_state_abbreviation(state_code)
    seq_code = format_engineer_sequence(sequence)
    dist_code = district_code(district_name)
    ddmm = joining_date.strftime("%d%m")
    return f"{yy}{st_code}CER{seq_code}{dist_code}{ddmm}"


def next_inspection_sequence(session: Session, department_id: str) -> int:
    """
    Atomically reserve the next Inspection sequence for a department inside the
    active transaction. Row-locked until commit; rollback releases the number.
    """
    dialect = session.get_bind().dialect.name
    if dialect == "mysql":
        from sqlalchemy.dialects.mysql import insert

        stmt = insert(InspectionIdCounter).values(
            department_id=department_id, last_sequence=1
        ).on_duplicate_key_update(last_sequence=InspectionIdCounter.last_sequence + 1)
    elif dialect == "sqlite":
        from sqlalchemy.dialects.sqlite import insert

        stmt = insert(InspectionIdCounter).values(
            department_id=department_id, last_sequence=1
        ).on_conflict_do_update(
            index_elements=["department_id"],
            set_={"last_sequence": InspectionIdCounter.last_sequence + 1},
        )
    else:
        raise IdGenerationError(f"Unsupported database dialect: {dialect}")

    session.execute(stmt)
    return session.execute(
        select(InspectionIdCounter.last_sequence)
        .where(InspectionIdCounter.department_id == department_id)
        .with_for_update()
    ).scalar_one()


def build_inspection_id(
    state_code: str,
    sequence: int,
    now: Optional[datetime] = None,
) -> str:
    """
    Build a unique Inspection ID: INSP-{YY}{STATE_CODE}-{SEQUENCE:04d}.
    Example: INSP-26GJ-0001
    """
    if not isinstance(sequence, int) or sequence < 1:
        raise IdGenerationError(f"Invalid inspection sequence: {sequence!r}")

    moment = now.astimezone(IST) if now else datetime.now(IST)
    yy = moment.strftime("%y")
    st_code = resolve_state_abbreviation(state_code)
    return f"INSP-{yy}{st_code}-{sequence:04d}"


def next_assignment_sequence(session: Session, department_id: str) -> int:
    """
    Atomically reserve the next Inspection Assignment sequence for a department inside the
    active transaction. Row-locked until commit; rollback releases the number.
    """
    dialect = session.get_bind().dialect.name
    if dialect == "mysql":
        from sqlalchemy.dialects.mysql import insert

        stmt = insert(AssignmentIdCounter).values(
            department_id=department_id, last_sequence=1
        ).on_duplicate_key_update(last_sequence=AssignmentIdCounter.last_sequence + 1)
    elif dialect == "sqlite":
        from sqlalchemy.dialects.sqlite import insert

        stmt = insert(AssignmentIdCounter).values(
            department_id=department_id, last_sequence=1
        ).on_conflict_do_update(
            index_elements=["department_id"],
            set_={"last_sequence": AssignmentIdCounter.last_sequence + 1},
        )
    else:
        raise IdGenerationError(f"Unsupported database dialect: {dialect}")

    session.execute(stmt)
    return session.execute(
        select(AssignmentIdCounter.last_sequence)
        .where(AssignmentIdCounter.department_id == department_id)
        .with_for_update()
    ).scalar_one()


def build_assignment_id(
    state_code: str,
    sequence: int,
    now: Optional[datetime] = None,
) -> str:
    """
    Build a unique Inspection Assignment ID: ASGN-{YY}{STATE_CODE}-{SEQUENCE:04d}.
    Example: ASGN-26MH-0001
    """
    if not isinstance(sequence, int) or sequence < 1:
        raise IdGenerationError(f"Invalid assignment sequence: {sequence!r}")

    moment = now.astimezone(IST) if now else datetime.now(IST)
    yy = moment.strftime("%y")
    st_code = resolve_state_abbreviation(state_code)
    return f"ASGN-{yy}{st_code}-{sequence:04d}"
