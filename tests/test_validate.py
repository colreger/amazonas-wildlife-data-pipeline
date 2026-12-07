import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dags"))

from amazonas.validate import row_hash, validate_row  # noqa: E402

LICENSE = "http://creativecommons.org/licenses/by/4.0/legalcode"


def test_valid_row():
    assert validate_row([1, "Jacana jacana", "2025-01-05", None, LICENSE]) == []


def test_missing_date_is_allowed():
    assert validate_row([1, "Jacana jacana", None, None, LICENSE]) == []


def test_empty_row_from_followup_is_rejected_with_all_reasons():
    assert validate_row([None, "", None, None, None]) == [
        "missing_gbif_id",
        "missing_species",
        "missing_license",
    ]


def test_invalid_values():
    assert validate_row(["abc", "X", "2025-13-40", None, LICENSE]) == ["invalid_gbif_id", "invalid_date"]
    assert validate_row([True, "X", None, None, LICENSE]) == ["invalid_gbif_id"]
    assert validate_row([-5, "X", None, None, LICENSE]) == ["invalid_gbif_id"]


def test_malformed_row():
    assert validate_row([1, "X"]) == ["malformed_row"]
    assert validate_row("not a list") == ["malformed_row"]


def test_hash_ignores_gbif_id_and_detects_changes():
    a = [1, "Jacana jacana", "2025-01-05", None, LICENSE]
    assert row_hash(a) == row_hash([2, *a[1:]])
    assert row_hash(a) != row_hash([1, "Jacana jacana", "2025-01-06", None, LICENSE])
