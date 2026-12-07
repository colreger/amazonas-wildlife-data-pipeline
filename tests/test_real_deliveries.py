"""Prüft die echten Lieferungen gegen die erwarteten Zahlen aus dem Plan."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "dags"))

from amazonas.validate import validate_row  # noqa: E402


def _load(name):
    return json.loads((ROOT / "data" / name).read_text())


def test_snapshot_has_765_valid_rows_and_374_species():
    rows = _load("amazon_gbif.json")
    valid = [r for r in rows if not validate_row(r)]
    assert len(valid) == 765
    assert len({r[0] for r in valid}) == 765
    assert len({r[1] for r in valid}) == 374


def test_followup_has_13_valid_and_1_rejected():
    rows = _load("amazon_gbif_followup.json")
    assert sum(1 for r in rows if validate_row(r)) == 1
    assert sum(1 for r in rows if not validate_row(r)) == 13
