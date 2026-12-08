"""Request validation for department registration. Returns clean values + field errors."""

import re
import unicodedata
from typing import Dict, Tuple

EMAIL_PATTERN = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
PHONE_PATTERN = re.compile(r"^[+]?[0-9][0-9\s\-()]{8,17}$")
_CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f]")

MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 128

REQUIRED_FIELDS = (
    "state_id",
    "district_id",
    "governing_body_type",
    "governing_body_id",
    "department_name",
    "department_head",
    "official_email",
    "contact_number",
    "password",
    "confirm_password",
)


def _clean_text(value) -> str:
    if not isinstance(value, str):
        return ""
    return re.sub(r"\s+", " ", _CONTROL_CHARS.sub(" ", value)).strip()


def normalize_name_key(name: str) -> str:
    """Case/spacing/punctuation-insensitive key used for duplicate-department detection."""
    folded = unicodedata.normalize("NFKD", name).casefold()
    return re.sub(r"[^a-z0-9]+", "", folded)[:150]


def _valid_phone(raw: str) -> bool:
    if not PHONE_PATTERN.match(raw):
        return False
    digits = re.sub(r"\D", "", raw)
    if raw.startswith("+91"):
        return len(digits) == 12
    return 10 <= len(digits) <= 12


def validate_registration_payload(payload) -> Tuple[Dict[str, str], Dict[str, str]]:
    """
    Returns (clean_values, field_errors). `field_errors` is empty when valid.
    Jurisdiction *existence* is verified separately against the government directory.
    """
    errors: Dict[str, str] = {}
    if not isinstance(payload, dict):
        return {}, {"_form": "Invalid registration request."}

    clean: Dict[str, str] = {}

    for key in ("state_id", "district_id", "governing_body_type", "governing_body_id"):
        value = _clean_text(payload.get(key))
        if not value or len(value) > 40 or not re.fullmatch(r"[A-Za-z0-9_\-]+", value):
            errors[key] = "Please select a valid jurisdiction option."
        clean[key] = value

    name = _clean_text(payload.get("department_name"))
    if len(name) < 3 or len(name) > 150:
        errors["department_name"] = "Department name must be between 3 and 150 characters."
    clean["department_name"] = name

    head = _clean_text(payload.get("department_head"))
    if len(head) < 3 or len(head) > 100:
        errors["department_head"] = "Department head name must be between 3 and 100 characters."
    clean["department_head"] = head

    email = _clean_text(payload.get("official_email")).lower()
    if not email or len(email) > 254 or not EMAIL_PATTERN.match(email):
        errors["official_email"] = "Please enter a valid official email address."
    clean["official_email"] = email

    phone = _clean_text(payload.get("contact_number"))
    if not phone or not _valid_phone(phone):
        errors["contact_number"] = "Please enter a valid contact number."
    clean["contact_number"] = phone

    password = payload.get("password")
    confirm = payload.get("confirm_password")
    if not isinstance(password, str) or not password:
        errors["password"] = "Password is required."
    elif len(password) < MIN_PASSWORD_LENGTH:
        errors["password"] = "Password must be at least 8 characters long."
    elif len(password) > MAX_PASSWORD_LENGTH:
        errors["password"] = "Password must not exceed 128 characters."
    if not isinstance(confirm, str) or not confirm:
        errors["confirm_password"] = "Please confirm your password."
    elif isinstance(password, str) and password != confirm:
        errors["confirm_password"] = "Passwords do not match."

    # Passwords pass through untouched (no trimming) and are never logged.
    clean["password"] = password if isinstance(password, str) else ""
    return clean, errors
