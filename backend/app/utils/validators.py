"""Request validation for department registration. Returns clean values + field errors."""

import math
import re
import unicodedata
from datetime import date, datetime, timedelta
from typing import Dict, Optional, Tuple
from zoneinfo import ZoneInfo

EMAIL_PATTERN = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
PHONE_PATTERN = re.compile(r"^[+]?[0-9][0-9\s\-()]{8,17}$")
MOBILE_CHARS_PATTERN = re.compile(r"^[+]?[0-9][0-9\s\-]{8,16}$")
ISO_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_NAME_DISALLOWED = re.compile(r"[0-9<>@#$%^&*=+{}\[\]|\\/_;~`]")
_CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f]")

ENGINEER_OTHER_QUALIFICATION = "Other (Specify)"
ENGINEER_QUALIFICATIONS = (
    "Diploma in Civil Engineering",
    "B.E. in Civil Engineering",
    "B.Tech in Civil Engineering",
    "M.E. in Civil Engineering",
    "M.Tech in Civil Engineering",
    "M.E. in Structural Engineering",
    "M.Tech in Transportation Engineering",
    "M.Tech in Highway Engineering",
    "M.Tech in Geotechnical Engineering",
    "M.Tech in Environmental Engineering",
    "M.Tech in Construction Management",
    ENGINEER_OTHER_QUALIFICATION,
)

INSPECTION_DAMAGE_TYPES = (
    "Potholes",
    "Cracks",
    "Surface Deterioration",
    "Edge Damage",
    "Rutting",
    "Uneven Surface",
    "Other",
)
INSPECTION_DAMAGE_SEVERITIES = ("Minor", "Moderate", "Severe", "Critical")
INSPECTION_SAFETY_CONDITIONS = ("Safe", "Unsafe")
INSPECTION_SAFETY_HAZARDS = (
    "Poor Visibility",
    "Waterlogging",
    "Open Drainage",
    "Exposed Manholes",
    "Dangerous Road Edges",
    "Loose Debris",
    "Other",
)
INSPECTION_MAINTENANCE_ACTIONS = (
    "Pothole Patching",
    "Crack Sealing",
    "Surface Resurfacing",
    "Road Reconstruction",
    "Drainage Repair",
    "Immediate Safety Measures",
    "Other (Specify)",
    "No Maintenance Required",
)
INSPECTION_PRIORITIES = ("Immediate", "High", "Moderate", "Low")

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


def _valid_mobile_number(raw: str) -> bool:
    if not MOBILE_CHARS_PATTERN.match(raw):
        return False
    compact = re.sub(r"[\s\-]", "", raw)
    return bool(re.fullmatch(r"(?:\+91)?[6-9]\d{9}", compact))


def _parse_iso_date(raw: str) -> Optional[date]:
    if not raw or not ISO_DATE_PATTERN.match(raw):
        return None
    try:
        return date.fromisoformat(raw)
    except ValueError:
        return None


def _full_years_between(earlier: date, later: date) -> int:
    return later.year - earlier.year - ((later.month, later.day) < (earlier.month, earlier.day))


def validate_engineer_payload(
    payload, today: Optional[date] = None
) -> Tuple[Dict[str, object], Dict[str, str]]:
    """
    Validate Civil Engineer creation fields. Department details are never read from
    the request body; they are resolved strictly from the authenticated Primary Admin.
    """
    errors: Dict[str, str] = {}
    if not isinstance(payload, dict):
        return {}, {"_form": "Invalid engineer creation request."}

    ref_today = today or date.today()
    clean: Dict[str, object] = {}

    full_name = _clean_text(payload.get("full_name"))
    if not full_name:
        errors["full_name"] = "Full Name is required."
    elif len(full_name) < 2 or len(full_name) > 120:
        errors["full_name"] = "Full Name must be between 2 and 120 characters."
    elif not any(ch.isalpha() for ch in full_name) or _NAME_DISALLOWED.search(full_name):
        errors["full_name"] = "Please enter a valid full name using alphabetic characters."
    clean["full_name"] = full_name

    raw_dob = _clean_text(payload.get("date_of_birth"))
    dob = _parse_iso_date(raw_dob)
    if not raw_dob:
        errors["date_of_birth"] = "Date of Birth is required."
    elif dob is None or dob.year < 1930:
        errors["date_of_birth"] = "Please enter a valid Date of Birth."
    elif dob >= ref_today:
        errors["date_of_birth"] = "Date of Birth must be in the past."
    elif _full_years_between(dob, ref_today) < 18:
        errors["date_of_birth"] = "Engineer must be at least 18 years old."
    clean["date_of_birth"] = dob

    mobile = _clean_text(payload.get("mobile_number"))
    if not mobile:
        errors["mobile_number"] = "Mobile Number is required."
    elif not _valid_mobile_number(mobile):
        errors["mobile_number"] = "Please enter a valid 10-digit mobile number."
    clean["mobile_number"] = mobile

    email = _clean_text(payload.get("email")).lower()
    if not email:
        errors["email"] = "Email Address is required."
    elif len(email) > 254 or not EMAIL_PATTERN.match(email):
        errors["email"] = "Please enter a valid email address."
    clean["email"] = email

    qualification = _clean_text(payload.get("qualification"))
    clean["qualification"] = qualification
    clean["other_qualification"] = None
    if not qualification:
        errors["qualification"] = "Qualification is required."
    elif qualification not in ENGINEER_QUALIFICATIONS:
        errors["qualification"] = "Please select a valid qualification from the list."
    elif qualification == ENGINEER_OTHER_QUALIFICATION:
        raw_other = payload.get("other_qualification")
        if raw_other is None:
            raw_other = payload.get("custom_qualification")
        other_qual = _clean_text(raw_other)
        if not other_qual:
            errors["other_qualification"] = "Please specify the qualification."
        elif len(other_qual) < 2 or len(other_qual) > 150 or not any(c.isalpha() for c in other_qual):
            errors["other_qualification"] = (
                "Specified qualification must be between 2 and 150 characters."
            )
        elif re.search(r"[<>]", other_qual):
            errors["other_qualification"] = "Please enter a valid qualification title."
        clean["other_qualification"] = other_qual

    raw_joining = _clean_text(payload.get("joining_date"))
    joining_date = _parse_iso_date(raw_joining)
    if not raw_joining:
        errors["joining_date"] = "Joining Date is required."
    elif joining_date is None or joining_date.year < 1950:
        errors["joining_date"] = "Please enter a valid Joining Date."
    elif joining_date > ref_today + timedelta(days=366):
        errors["joining_date"] = "Joining Date cannot be more than one year in the future."
    elif dob is not None and _full_years_between(dob, joining_date) < 18:
        errors["joining_date"] = "Joining Date must be at least 18 years after Date of Birth."
    clean["joining_date"] = joining_date

    return clean, errors


def _clean_multiline(value, max_len: int = 2000) -> str:
    if not isinstance(value, str):
        return ""
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", value).strip()
    return cleaned[:max_len]


def _parse_bool_flag(raw) -> Optional[bool]:
    if isinstance(raw, bool):
        return raw
    if isinstance(raw, str):
        norm = raw.strip().lower()
        if norm in {"yes", "true", "1"}:
            return True
        if norm in {"no", "false", "0"}:
            return False
    return None


def _clean_string_list(raw) -> list:
    if not isinstance(raw, list):
        return []
    seen = set()
    result = []
    for item in raw:
        val = _clean_text(item)
        if val and val not in seen:
            seen.add(val)
            result.append(val)
    return result


def validate_inspection_payload(
    payload,
    inspection_date: date,
    strict: bool = False,
    allow_manual_pin: bool = False,
) -> Tuple[Dict[str, object], Dict[str, str]]:
    """
    Validate New Inspection fields.
    - strict=False (Draft): validates formats and option membership for provided values
      while permitting incomplete sections.
    - strict=True (Final Submission): enforces all mandatory and conditional rules.
    """
    errors: Dict[str, str] = {}
    if not isinstance(payload, dict):
        return {}, {"_form": "Invalid inspection request."}

    clean: Dict[str, object] = {}

    # Section B: Road Information
    road_id = _clean_text(payload.get("road_id"))
    if road_id:
        if len(road_id) > 64 or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9\-_/\s]{0,63}", road_id):
            errors["road_id"] = "Enter a valid alphanumeric Road ID."
    elif strict and not (allow_manual_pin and str(payload.get("location_match_status") or "").lower() == "unmatched"):
        errors["road_id"] = "Road ID is required."
    clean["road_id"] = road_id or None

    road_name = _clean_text(payload.get("road_name"))
    if road_name and len(road_name) > 150:
        errors["road_name"] = "Road Name must not exceed 150 characters."
    clean["road_name"] = road_name or None

    road_location = _clean_text(payload.get("road_location"))
    if road_location:
        if len(road_location) < 3 or len(road_location) > 255:
            errors["road_location"] = "Road Location must be between 3 and 255 characters."
    elif strict:
        errors["road_location"] = "Road Location is required."
    clean["road_location"] = road_location or None

    clean.update(_validate_inspection_location(payload, errors))
    _validate_actual_inspection_location(payload, clean, errors)

    additional_loc = _clean_multiline(payload.get("additional_location_details"), 500)
    clean["additional_location_details"] = additional_loc or None

    # Section D: Damage Assessment
    raw_damage_present = payload.get("is_damage_present")
    is_damage_present = _parse_bool_flag(raw_damage_present)
    if raw_damage_present not in (None, "") and is_damage_present is None:
        errors["is_damage_present"] = "Please select Yes or No for damage presence."
    elif strict and is_damage_present is None:
        errors["is_damage_present"] = "Please indicate whether road damage is present."
    clean["is_damage_present"] = is_damage_present

    damage_types = _clean_string_list(payload.get("damage_types"))
    damage_severity = _clean_text(payload.get("damage_severity"))
    other_damage_type = _clean_text(payload.get("other_damage_type"))
    damage_remarks = _clean_multiline(payload.get("damage_remarks"), 2000)

    if is_damage_present is False:
        damage_types = []
        damage_severity = ""
        other_damage_type = ""
    else:
        invalid_dmg = [d for d in damage_types if d not in INSPECTION_DAMAGE_TYPES]
        if invalid_dmg:
            errors["damage_types"] = "One or more selected damage types are invalid."
        elif strict and is_damage_present is True and not damage_types:
            errors["damage_types"] = "Select at least one damage type."

        if damage_severity and damage_severity not in INSPECTION_DAMAGE_SEVERITIES:
            errors["damage_severity"] = "Select a valid overall damage severity."
        elif strict and is_damage_present is True and not damage_severity:
            errors["damage_severity"] = "Select the overall damage severity."

        if "Other" in damage_types:
            if other_damage_type and len(other_damage_type) > 150:
                errors["other_damage_type"] = "Other damage type must not exceed 150 characters."
            elif strict and is_damage_present is True and not other_damage_type:
                errors["other_damage_type"] = "Please specify the other damage type."
        else:
            other_damage_type = ""

    clean["damage_types"] = damage_types
    clean["damage_severity"] = damage_severity or None
    clean["other_damage_type"] = other_damage_type or None
    clean["damage_remarks"] = damage_remarks or None

    # Section E: Safety Assessment
    safety_condition = _clean_text(payload.get("safety_condition"))
    if safety_condition and safety_condition not in INSPECTION_SAFETY_CONDITIONS:
        errors["safety_condition"] = "Select Safe or Unsafe for road safety condition."
    elif strict and not safety_condition:
        errors["safety_condition"] = "Road Safety Condition is required."
    clean["safety_condition"] = safety_condition or None

    safety_hazards = _clean_string_list(payload.get("safety_hazards"))
    other_safety_hazard = _clean_text(payload.get("other_safety_hazard"))
    safety_remarks = _clean_multiline(payload.get("safety_remarks"), 2000)

    if safety_condition == "Safe":
        safety_hazards = []
        other_safety_hazard = ""
    else:
        invalid_hazards = [h for h in safety_hazards if h not in INSPECTION_SAFETY_HAZARDS]
        if invalid_hazards:
            errors["safety_hazards"] = "One or more selected safety hazards are invalid."
        elif strict and safety_condition == "Unsafe" and not safety_hazards:
            errors["safety_hazards"] = "Select at least one safety hazard."

        if "Other" in safety_hazards:
            if other_safety_hazard and len(other_safety_hazard) > 150:
                errors["other_safety_hazard"] = "Other hazard must not exceed 150 characters."
            elif strict and safety_condition == "Unsafe" and not other_safety_hazard:
                errors["other_safety_hazard"] = "Please specify the other safety hazard."
        else:
            other_safety_hazard = ""

        if strict and safety_condition == "Unsafe" and not safety_remarks:
            errors["safety_remarks"] = "Safety remarks are required when the road is marked Unsafe."

    clean["safety_hazards"] = safety_hazards
    clean["other_safety_hazard"] = other_safety_hazard or None
    clean["safety_remarks"] = safety_remarks or None

    # Section F: Maintenance Planning
    maintenance_action = _clean_text(payload.get("proposed_maintenance_action"))
    if maintenance_action and maintenance_action not in INSPECTION_MAINTENANCE_ACTIONS:
        errors["proposed_maintenance_action"] = "Select a valid maintenance action."
    elif strict and not maintenance_action:
        errors["proposed_maintenance_action"] = "Proposed Maintenance Action is required."
    clean["proposed_maintenance_action"] = maintenance_action or None

    other_maintenance_action = _clean_text(payload.get("other_maintenance_action"))
    if maintenance_action == "Other (Specify)":
        if other_maintenance_action and len(other_maintenance_action) > 150:
            errors["other_maintenance_action"] = (
                "Other maintenance action must not exceed 150 characters."
            )
        elif strict and not other_maintenance_action:
            errors["other_maintenance_action"] = "Please specify the proposed maintenance action."
    else:
        other_maintenance_action = ""
    clean["other_maintenance_action"] = other_maintenance_action or None

    raw_deadline = _clean_text(payload.get("proposed_maintenance_deadline"))
    deadline = _parse_iso_date(raw_deadline) if raw_deadline else None
    if maintenance_action == "No Maintenance Required":
        deadline = None
    else:
        if raw_deadline:
            if deadline is None:
                errors["proposed_maintenance_deadline"] = (
                    "Please enter a valid Proposed Maintenance Deadline."
                )
            elif deadline < inspection_date:
                errors["proposed_maintenance_deadline"] = (
                    "Proposed Maintenance Deadline cannot be earlier than the inspection date."
                )
        elif strict and maintenance_action:
            errors["proposed_maintenance_deadline"] = (
                "Proposed Maintenance Deadline is required."
            )
    clean["proposed_maintenance_deadline"] = deadline

    maintenance_remarks = _clean_multiline(payload.get("maintenance_remarks"), 2000)
    clean["maintenance_remarks"] = maintenance_remarks or None

    # Section G: Recommended Priority & Justification
    recommended_priority = _clean_text(payload.get("recommended_priority"))
    if recommended_priority and recommended_priority not in INSPECTION_PRIORITIES:
        errors["recommended_priority"] = "Select a valid recommended priority."
    elif strict and not recommended_priority:
        errors["recommended_priority"] = "Recommended Priority is required."
    clean["recommended_priority"] = recommended_priority or None

    priority_justification = _clean_multiline(payload.get("priority_justification"), 2000)
    if strict and not priority_justification:
        errors["priority_justification"] = "Priority Justification is required."
    elif priority_justification and len(priority_justification) < 5 and strict:
        errors["priority_justification"] = (
            "Please provide a clear justification for the selected priority."
        )
    clean["priority_justification"] = priority_justification or None

    return clean, errors


_ROAD_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9\-_/\s]{0,63}$")


def normalize_road_id(raw_road_id) -> str:
    """Canonical display-safe Road ID (trimmed, internal whitespace collapsed)."""
    return _clean_text(raw_road_id)


def normalized_road_key(raw_road_id) -> str:
    """Case-insensitive canonical Road ID key used to prevent duplicate active assignments."""
    return normalize_road_id(raw_road_id).upper()


def _parse_ist_deadline(raw_deadline, ist_tz) -> Optional[datetime]:
    text_val = _clean_text(raw_deadline)
    if not text_val:
        return None
    # Accept ISO forms like '2026-12-20T14:30', '2026-12-20T14:30:00', or with offset/'+05:30'/'Z'
    normalized = text_val.replace(" ", "T")
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError:
        return None
    if parsed.tzinfo is not None:
        return parsed.astimezone(ist_tz).replace(tzinfo=None)
    return parsed


def validate_assignment_payload(
    payload,
    now_ist: datetime,
    ist_tz,
    *,
    is_create: bool = True,
    require_future_deadline: bool = True,
    is_admin: bool = True,
) -> Tuple[Dict[str, object], Dict[str, str]]:
    """
    Validate Inspection Assignment create/update payload.
    - Returns (clean_values, field_errors).
    - Keeps Road ID normalization canonical (`normalize_road_id` / `normalized_road_key`).
    """
    errors: Dict[str, str] = {}
    if not isinstance(payload, dict):
        return {}, {"_form": "Invalid assignment request."}

    clean: Dict[str, object] = {}

    clean.update(_validate_inspection_location(payload, errors))

    manual_pin = str(clean.get("location_match_status") or "").lower() == "unmatched"
    has_segment_match = bool(clean.get("road_segment_id"))
    if is_admin and is_create and (manual_pin or str(clean.get("location_source") or "").lower() == "manual_pin"):
        errors["location_match_status"] = (
            "Unmatched manual pins are not allowed. Select a point near an active SRAMS road segment."
        )
    if is_create or "road_id" in payload:
        road_id = normalize_road_id(payload.get("road_id"))
        if manual_pin:
            if road_id:
                errors["road_id"] = "An unmatched manual pin cannot include a road ID."
            road_id = None
        elif not road_id and not has_segment_match:
            errors["road_id"] = "Road ID is required."
        elif road_id and (len(road_id) > 64 or not _ROAD_ID_PATTERN.match(road_id)):
            errors["road_id"] = "Enter a valid alphanumeric Road ID."
        clean["road_id"] = road_id or None
        clean["normalized_road_id"] = normalized_road_key(road_id) if road_id else None

    if is_create or "road_name" in payload:
        road_name = _clean_text(payload.get("road_name"))
        if not road_name:
            errors["road_name"] = "Road Name is required."
        elif len(road_name) < 2 or len(road_name) > 150:
            errors["road_name"] = "Road Name must be between 2 and 150 characters."
        clean["road_name"] = road_name

    if is_create or "location" in payload:
        location = _clean_text(payload.get("location"))
        if not location:
            errors["location"] = "Location is required."
        elif len(location) < 3 or len(location) > 255:
            errors["location"] = "Location must be between 3 and 255 characters."
        clean["location"] = location

    if is_create or "assigned_engineer_id" in payload:
        eng_id = _clean_text(payload.get("assigned_engineer_id")).upper()
        if not eng_id:
            errors["assigned_engineer_id"] = "Assigned Engineer is required."
        clean["assigned_engineer_id"] = eng_id

    if is_create or "deadline" in payload:
        raw_deadline = payload.get("deadline")
        deadline_dt = _parse_ist_deadline(raw_deadline, ist_tz)
        if not _clean_text(raw_deadline):
            errors["deadline"] = "Inspection Deadline is required."
        elif deadline_dt is None:
            errors["deadline"] = "Enter a valid Inspection Deadline date and time."
        else:
            now_naive = (
                now_ist.astimezone(ist_tz).replace(tzinfo=None)
                if now_ist.tzinfo is not None
                else now_ist
            )
            if require_future_deadline and deadline_dt <= now_naive:
                errors["deadline"] = "Inspection Deadline must be in the future."
        clean["deadline"] = deadline_dt

    if not is_create and is_admin and "correction_reason" in payload:
        reason = _clean_multiline(payload.get("correction_reason"), 500)
        clean["correction_reason"] = reason

    return clean, errors


def _validate_inspection_location(payload: dict, errors: Dict[str, str]) -> Dict[str, object]:
    """Validate optional map-selected inspection metadata without requiring it for legacy forms."""
    output: Dict[str, object] = {}
    if not any(key in payload for key in (
        "road_segment_id", "latitude", "longitude", "location_match_status",
        "location_source", "admin_region_id", "admin_region_name", "match_distance_m",
    )):
        return output
    raw_lat, raw_lon = payload.get("latitude"), payload.get("longitude")
    if raw_lat in (None, "") and raw_lon in (None, ""):
        output.update({
            "road_segment_id": str(payload.get("road_segment_id") or "").strip() or None,
            "latitude": None,
            "longitude": None,
            "location_match_status": None,
            "location_source": None,
            "admin_region_id": str(payload.get("admin_region_id") or "").strip() or None,
            "admin_region_name": str(payload.get("admin_region_name") or "").strip()[:200] or None,
            "match_distance_m": None,
        })
        return output
    try:
        lat, lon = float(raw_lat), float(raw_lon)
        if not (math.isfinite(lat) and math.isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180):
            raise ValueError
    except (TypeError, ValueError):
        errors["latitude"] = "Provide valid WGS84 latitude and longitude together."
        errors["longitude"] = "Provide valid WGS84 latitude and longitude together."
        return output
    status = str(payload.get("location_match_status") or "matched").strip().lower()
    segment_id = str(payload.get("road_segment_id") or "").strip()
    source = str(payload.get("location_source") or ("manual_pin" if status == "unmatched" else "road_segment")).strip().lower()
    if status not in {"matched", "unmatched"}:
        errors["location_match_status"] = "Invalid location match status."
    if status == "matched" and (not segment_id or len(segment_id) > 36):
        errors["road_segment_id"] = "Select an imported SRAMS road segment before saving a matched location."
    if status == "unmatched" and segment_id:
        errors["road_segment_id"] = "An unmatched manual pin cannot include a road segment."
    if source not in {"map_pin", "road_segment", "manual_pin"}:
        errors["location_source"] = "Invalid location source."
    if status == "unmatched" and (source != "manual_pin" or payload.get("manual_pin_confirmed") is not True):
        errors["manual_pin_confirmed"] = "Explicitly confirm that this location has no verified road match."
    raw_distance = payload.get("match_distance_m")
    distance = None
    if raw_distance not in (None, ""):
        try:
            distance = float(raw_distance)
            if not math.isfinite(distance) or distance < 0 or distance > 10000:
                raise ValueError
        except (TypeError, ValueError):
            errors["match_distance_m"] = "Match distance must be a valid non-negative number."
    output.update({
        "road_segment_id": segment_id or None,
        "latitude": lat,
        "longitude": lon,
        "location_match_status": status,
        "location_source": source,
        "admin_region_id": str(payload.get("admin_region_id") or "").strip() or None,
        "admin_region_name": str(payload.get("admin_region_name") or "").strip()[:200] or None,
        "match_distance_m": distance,
        "manual_pin_confirmed": payload.get("manual_pin_confirmed") is True,
    })
    return output


def _validate_actual_inspection_location(payload: dict, clean: Dict[str, object], errors: Dict[str, str]) -> None:
    keys = ("actual_latitude", "actual_longitude", "actual_gps_accuracy_m", "actual_location_captured_at", "actual_location_source")
    if not any(key in payload for key in keys):
        return
    raw_lat, raw_lon = payload.get("actual_latitude"), payload.get("actual_longitude")
    if raw_lat in (None, "") and raw_lon in (None, ""):
        clean.update({key: None for key in keys})
        return
    try:
        lat, lon = float(raw_lat), float(raw_lon)
        if not (math.isfinite(lat) and math.isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180):
            raise ValueError
    except (TypeError, ValueError):
        errors["actual_latitude"] = "Provide valid actual WGS84 coordinates."
        errors["actual_longitude"] = "Provide valid actual WGS84 coordinates."
        return
    try:
        accuracy = float(payload.get("actual_gps_accuracy_m"))
        if not math.isfinite(accuracy) or accuracy < 0 or accuracy > 10000:
            raise ValueError
    except (TypeError, ValueError):
        errors["actual_gps_accuracy_m"] = "Provide a valid non-negative GPS accuracy in metres."
        accuracy = None
    raw_time = str(payload.get("actual_location_captured_at") or "").strip()
    try:
        captured_at = datetime.fromisoformat(raw_time.replace("Z", "+00:00"))
        if captured_at.tzinfo is not None:
            captured_at = captured_at.astimezone(ZoneInfo("Asia/Kolkata")).replace(tzinfo=None)
    except ValueError:
        errors["actual_location_captured_at"] = "Provide a valid ISO capture timestamp."
        captured_at = None
    source = str(payload.get("actual_location_source") or "").strip().lower()
    if source != "gps":
        errors["actual_location_source"] = "Actual location must identify GPS as its source."
    if errors.get("actual_gps_accuracy_m") or errors.get("actual_location_captured_at") or errors.get("actual_location_source"):
        return
    clean.update({
        "actual_latitude": lat,
        "actual_longitude": lon,
        "actual_gps_accuracy_m": accuracy,
        "actual_location_captured_at": captured_at,
        "actual_location_source": source,
    })
