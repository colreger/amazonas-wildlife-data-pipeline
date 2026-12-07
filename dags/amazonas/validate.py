"""Prüfregeln für eine Lieferungszeile — reiner Python-Code ohne Airflow, damit er testbar ist.

Zeilenformat der Lieferung: [gbif_id, species, observed_on, rights_holder, license_url]
"""
from __future__ import annotations

import hashlib
import json
from datetime import date


def validate_row(row: object) -> list[str]:
    """Gibt die Ablehnungsgründe zurück; leere Liste = Zeile ist gültig."""
    if not isinstance(row, list) or len(row) != 5:
        return ["malformed_row"]
    gbif_id, species, observed_on, _rights_holder, license_url = row
    reasons = []

    if gbif_id is None:
        reasons.append("missing_gbif_id")
    elif isinstance(gbif_id, bool) or not isinstance(gbif_id, int) or gbif_id <= 0:
        reasons.append("invalid_gbif_id")

    if not isinstance(species, str) or not species.strip():
        reasons.append("missing_species")

    if not isinstance(license_url, str) or not license_url.strip():
        reasons.append("missing_license")

    # Ein fehlendes Datum ist erlaubt, ein unlesbares nicht.
    if observed_on is not None:
        try:
            date.fromisoformat(observed_on)
        except (TypeError, ValueError):
            reasons.append("invalid_date")

    return reasons


def row_hash(row: list) -> str:
    """Prüfwert über die beschreibenden Werte (alles außer der GBIF-ID).
    Gleicher Hash = Beobachtung unverändert."""
    _gbif_id, species, observed_on, rights_holder, license_url = row
    payload = json.dumps([species, observed_on, rights_holder, license_url], ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()
