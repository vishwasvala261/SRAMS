"""Pure-logic tests for Department ID components (no database)."""

from datetime import date, datetime, timedelta, timezone

import pytest

from app.services.id_generation_service import (
    IST,
    IdGenerationError,
    build_engineer_id,
    build_prefix,
    canonical_city_name,
    city_code,
    district_code,
    format_engineer_sequence,
    format_serial,
    registration_ddmm,
)
from app.utils.state_codes import LGD_STATE_TO_ABBREVIATION, state_abbreviation


@pytest.mark.parametrize(
    "name,expected",
    [
        ("Lucknow", "LC"),
        ("Pune", "PN"),
        ("Surat", "SR"),
        ("  new   delhi ", "NW"),  # spaces removed: NEWDELHI -> N, W
        ("St. John's", "SJ"),  # special chars removed: STJOHNS -> S, J
        ("Ed", "ED"),  # 2 letters -> both
        ("A", "AX"),  # 1 letter padded
        ("", "XX"),
        ("123 456", "XX"),
        ("Mañgalore", "MN"),  # accents folded: MANGALORE -> M, N
    ],
)
def test_city_code_rules(name, expected):
    assert city_code(name) == expected


@pytest.mark.parametrize(
    "body,district,expected",
    [
        ("Pune Municipal Corporation", "Pune", "Pune"),
        ("Pimpri Chinchwad Municipal Corporation", "Pune", "Pimpri Chinchwad"),
        ("Pune Cantonment Board", "Pune", "Pune"),
        ("Baramati Panchayat Samiti", "Pune", "Baramati"),
        ("Pune Zilla Parishad", "Pune", "Pune"),
        ("Municipal Corporation", "Surat", "Surat"),  # only generic words -> district fallback
    ],
)
def test_canonical_city_name(body, district, expected):
    assert canonical_city_name(body, district) == expected


def test_state_mapping_is_controlled():
    assert state_abbreviation("27") == "MH"
    assert state_abbreviation("24") == "GJ"
    assert state_abbreviation("9") == "UP"
    assert state_abbreviation("999") is None
    assert all(len(v) == 2 and v.isupper() for v in LGD_STATE_TO_ABBREVIATION.values())
    assert len(set(LGD_STATE_TO_ABBREVIATION.values())) == len(LGD_STATE_TO_ABBREVIATION)


def test_prefix_matches_spec_examples():
    assert build_prefix("27", "Pune", datetime(2026, 12, 7, 12, tzinfo=IST)) == "MHPN0712"
    assert build_prefix("24", "Surat", datetime(2026, 12, 15, 12, tzinfo=IST)) == "GJSR1512"
    assert build_prefix("9", "Lucknow", datetime(2026, 11, 27, 12, tzinfo=IST)) == "UPLC2711"


def test_unmapped_state_is_rejected():
    with pytest.raises(IdGenerationError):
        build_prefix("999", "Pune", datetime(2026, 1, 1, tzinfo=IST))


def test_ddmm_uses_india_date_not_utc():
    # 20:00 UTC on 6 Dec is already 01:30 IST on 7 Dec.
    utc_moment = datetime(2026, 12, 6, 20, 0, tzinfo=timezone.utc)
    assert registration_ddmm(utc_moment) == "0712"
    assert registration_ddmm(datetime(2026, 12, 7, 0, 5, tzinfo=timezone(timedelta(hours=5, minutes=30)))) == "0712"


def test_serial_format_never_wraps():
    assert format_serial(1) == "01"
    assert format_serial(9) == "09"
    assert format_serial(99) == "99"
    assert format_serial(100) == "100"
    assert format_serial(1234) == "1234"


def test_engineer_id_matches_spec_example_and_sequence_rules():
    created_2026 = datetime(2026, 12, 9, 10, 0, tzinfo=IST)
    joining_27_nov = date(2026, 11, 27)

    assert district_code("Gandhinagar") == "GN"
    assert format_engineer_sequence(1) == "001"
    assert format_engineer_sequence(2) == "002"
    assert format_engineer_sequence(3) == "003"
    assert format_engineer_sequence(15) == "015"
    assert format_engineer_sequence(100) == "100"

    assert (
        build_engineer_id(
            state_code="24",
            district_name="Gandhinagar",
            sequence=1,
            joining_date=joining_27_nov,
            now=created_2026,
        )
        == "26GJCER001GN2711"
    )
    assert (
        build_engineer_id(
            state_code="27",
            district_name="Pune",
            sequence=15,
            joining_date=date(2026, 4, 5),
            now=created_2026,
        )
        == "26MHCER015PN0504"
    )
