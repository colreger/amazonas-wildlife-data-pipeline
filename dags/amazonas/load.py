"""Ladeprogramm: liest eine Lieferung, prüft jede Zeile und archiviert sie in raw.

Es wird nur angehängt (INSERT), nie geändert oder gelöscht. Jeder Aufruf
bekommt eine neue Ladekennung (load_id).
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from amazonas.validate import row_hash, validate_row


def load_delivery(conn, path: Path, delivery: str) -> dict:
    """Archiviert eine Lieferung in einer Transaktion. `conn` ist eine DB-API-Verbindung."""
    raw_bytes = path.read_bytes()
    rows = json.loads(raw_bytes)
    file_sha256 = hashlib.sha256(raw_bytes).hexdigest()

    records = []
    rejected = 0
    for row_num, row in enumerate(rows, start=1):
        reasons = validate_row(row)
        if reasons:
            rejected += 1
        # Ungültige Zeilen werden nur unverändert in raw_row gespeichert;
        # die typisierten Spalten bleiben leer (z. B. ein kaputtes Datum passt nicht in DATE).
        cells = [None] * 5 if reasons else row
        records.append(
            (
                row_num,
                json.dumps(row, ensure_ascii=False),
                *cells,
                not reasons,
                "; ".join(reasons) or None,
                None if reasons else row_hash(row),
            )
        )

    # Eine Transaktion: alles oder nichts.
    try:
        with conn.cursor() as cur:
            cur.execute(
                """INSERT INTO raw.load_runs (delivery, file_name, file_sha256, row_count)
                   VALUES (%s, %s, %s, %s) RETURNING load_id""",
                (delivery, path.name, file_sha256, len(rows)),
            )
            load_id = cur.fetchone()[0]
            cur.executemany(
                """INSERT INTO raw.delivery_rows
                     (load_id, row_num, raw_row, gbif_id, species, observed_on,
                      rights_holder, license_url, is_valid, reject_reason, row_hash)
                   VALUES (%s, %s, %s::jsonb, %s, %s, %s, %s, %s, %s, %s, %s)""",
                [(load_id, *r) for r in records],
            )
        conn.commit()
    except Exception:
        conn.rollback()
        raise

    return {"load_id": load_id, "delivery": delivery, "rows": len(rows), "rejected": rejected}
