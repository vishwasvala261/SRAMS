from datetime import date, datetime, timedelta

from app.services.id_generation_service import IST
from app.utils.validators import validate_assignment_payload, validate_inspection_payload


def _payload(**overrides):
    values = {
        "road_id": None,
        "road_name": "Unmatched manual pin",
        "location": "Manual pin selected on map",
        "latitude": 18.52,
        "longitude": 73.85,
        "location_match_status": "unmatched",
        "location_source": "manual_pin",
        "road_segment_id": None,
        "manual_pin_confirmed": True,
        "assigned_engineer_id": "ENG-1",
        "deadline": (datetime.now(IST) + timedelta(days=1)).isoformat(),
    }
    values.update(overrides)
    return values


def test_manual_pin_validates_without_road_or_segment_identity():
    clean, errors = validate_assignment_payload(_payload(), datetime.now(IST), IST)
    assert errors == {}
    assert clean["road_id"] is None
    assert clean["normalized_road_id"] is None
    assert clean["road_segment_id"] is None
    assert clean["location_match_status"] == "unmatched"
    assert clean["location_source"] == "manual_pin"
    assert clean["manual_pin_confirmed"] is True


def test_manual_pin_requires_explicit_confirmation():
    _, errors = validate_assignment_payload(
        _payload(manual_pin_confirmed=False), datetime.now(IST), IST
    )
    assert "manual_pin_confirmed" in errors


def test_manual_pin_rejects_road_or_segment_identity():
    _, road_errors = validate_assignment_payload(
        _payload(road_id="made-up-road"), datetime.now(IST), IST
    )
    _, segment_errors = validate_assignment_payload(
        _payload(road_segment_id="made-up-segment"), datetime.now(IST), IST
    )
    assert "road_id" in road_errors
    assert "road_segment_id" in segment_errors


def test_manual_pin_rejects_non_finite_or_out_of_range_coordinates():
    for lat, lon in ((float("nan"), 73.85), (91, 73.85), (18.52, 181)):
        _, errors = validate_assignment_payload(
            _payload(latitude=lat, longitude=lon), datetime.now(IST), IST
        )
        assert "latitude" in errors or "longitude" in errors


def test_actual_inspection_gps_is_validated_as_separate_data():
    clean, errors = validate_inspection_payload({
        "actual_latitude": 18.53,
        "actual_longitude": 73.86,
        "actual_gps_accuracy_m": 8.5,
        "actual_location_captured_at": "2026-12-11T12:00:00+05:30",
        "actual_location_source": "gps",
    }, date(2026, 12, 11), strict=False)
    assert errors == {}
    assert clean["actual_latitude"] == 18.53
    assert clean["actual_longitude"] == 73.86
    assert clean["actual_gps_accuracy_m"] == 8.5
    assert clean["actual_location_captured_at"].tzinfo is None
    assert clean["actual_location_source"] == "gps"


def test_actual_inspection_gps_rejects_invalid_accuracy_and_timestamp():
    _, errors = validate_inspection_payload({
        "actual_latitude": 18.53,
        "actual_longitude": 73.86,
        "actual_gps_accuracy_m": float("inf"),
        "actual_location_captured_at": "not-a-timestamp",
        "actual_location_source": "gps",
    }, date(2026, 12, 11), strict=False)
    assert "actual_gps_accuracy_m" in errors
    assert "actual_location_captured_at" in errors
