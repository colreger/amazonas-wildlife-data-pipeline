# Memory — Amazonas-Pipeline (Neuaufbau)

Last updated: 2026-12-07 (Europe/Berlin) · Branch `main` · Demo-Stand committet

Kontext: Neuaufbau des fertigen Projekts `../Amazonas Wildlife Data Pipeline` von null, um die
Skills `/architect`, `/review`, `/recover`, `/remember` zu testen. Am 2026-12-08 Interview
(Junior Data Engineer, Schwerpunkt Airflow) → Umfang gekürzt: kein dbt, Star Schema statt Data Vault.
Ordnernamen, die vom Original abweichen, bleiben so.

## What was built (alles getestet, committet)

| Datei | Stufe | Aufgabe |
|---|---|---|
| `compose.yaml` | Gerüst | `postgres` 17, `airflow` 3.4.0 standalone (8080, ohne Login), `grafana` 13.3.0 (3037, anonym lesend) |
| `airflow/Dockerfile` | Gerüst | Airflow-Image + pytest 9.2.0 (dbt entfernt) |
| `postgres/init/01-airflow-db.sh` | DB-Setup | Datenbank/Benutzer `airflow` |
| `postgres/init/02-schemas.sh` | DB-Setup | Schemas `raw`, `vault` (leer), `analytics`; `grafana_reader` nur lesend auf `analytics` |
| `dags/amazonas_pipeline.py` | Airflow | DAG `amazonas_pipeline` |
| `dags/amazonas/validate.py` | Laden/Prüfen | Prüfregeln + Hash, ohne Airflow testbar |
| `dags/amazonas/load.py` | Laden | Lieferung in `raw` archivieren (eine Transaktion, nur INSERT) |
| `dags/sql/create_tables.sql` | DB-Setup | Tabellen/Views, idempotent |
| `dags/sql/build_star_schema.sql` | Star Schema | pro Ladevorgang: `load_summary`, `dim_species`, Upsert `fct_observations` |
| `docs/datenbank-uebersicht.md` | Doku | Alle Datenbanken, Schemas, Tabellen, Rechte — einfach erklärt |
| `tests/test_validate.py`, `tests/test_real_deliveries.py` | Tests | 8 pytest-Tests |
| `grafana/provisioning/…`, `grafana/dashboards/amazonas.json` | Dashboard | Datenquelle (`grafana_reader`) + Dashboard |

DAG: `check_postgres` (Healthcheck, 3 Retries à 10 s) → `create_tables` → `load_snapshot` → `check_snapshot` (SQLCheckOperator 765/374) → `load_followup` → `build_star_schema` → `check_fct_columns` (SQLColumnCheckOperator) + `check_mart` + `check_idempotency` (beide SQLCheckOperator). `on_failure_callback` schreibt `PIPELINE-ALARM …` ins Task-Log.

Tabellen: `raw.load_runs`, `raw.delivery_rows`; `analytics.dim_species`, `analytics.fct_observations`, `analytics.load_summary`, Views `analytics.mart_species_month`, `analytics.rejected_rows`.

## Decisions made

- 2026-12-07: **kein dbt** (Stelle verlangt Airflow), **Star Schema statt Data Vault** (Data Vault zeigt das Original), Versionierungstest und README gestrichen; Healthcheck + Monitoring neu. Steht im Plan unter „Änderungen am 2026-12-07“.
- Grafana auf Port 3037 (3036 belegt das Original).
- Airflow-Schlüssel fest aus `.env`; DB-Verbindung `amazonas_db` als `AIRFLOW_CONN_AMAZONAS_DB` (JSON) in `compose.yaml`, Werte aus `.env`.
- Postgres-Healthcheck mit `pg_isready -h 127.0.0.1`.
- Airflow nutzt den Hauptbenutzer; eigene Benutzer `loader`/`dbt_runner` → `TODO.md`.

## Problems solved

- Hook liefert **psycopg 3**: mehrere SQL-Befehle mit Parametern in einem `execute` verboten → Befehle einzeln; `with conn:` schließt in psycopg 3 die Verbindung → explizit `commit`/`rollback`.
- Generierte Spalte `observed_month`: `date_trunc` auf `date` ist nicht immutable → `observed_on::timestamp`.
- `load_summary` bei leerer Lieferung: `count(b.gbif_id)` statt `count(*)`.
- Grafana „Abgewiesen im letzten Lauf“: letzter Lauf = ab letztem Snapshot-Ladevorgang (nicht Zeitfenster).

## How to run and check it (Demo)

```sh
cd ~/Desktop/PROJECTS/amazonas-v2
docker compose up -d --build --wait          # ca. 5 Min. beim ersten Mal
docker compose exec airflow pytest -q /opt/airflow/tests -p no:cacheprovider
```

Dann http://127.0.0.1:8080 → DAG `amazonas_pipeline` → Trigger; danach http://127.0.0.1:3037.

Getestet 2026-12-07 unter Testname `amazonas-v2-review` (danach gelöscht):
- Lauf 1: snapshot 765 neu; followup 10 neu, 3 unverändert, 0 aktualisiert, 1 abgewiesen; 775 Beobachtungen, 379 Arten, Mart-Summe 775.
- Lauf 2: snapshot 765 unverändert; followup 13 unverändert, 1 abgewiesen; Zahlen in fct/Mart gleich (idempotent).
- Healthcheck: `ALTER DATABASE amazonas ALLOW_CONNECTIONS false` → `check_postgres` scheitert nach 4 Versuchen (~40 s), Rest `upstream_failed`, nichts geladen, `PIPELINE-ALARM` im Log. (Postgres ganz stoppen geht nicht: Airflow-Metadaten liegen in derselben Instanz.)
- Grafana zeigt alle Felder mit Daten.
- `check_idempotency`: Lauf 1 und 2 grün; nach absichtlich verfälschter Zeile in `fct_observations` meldet Lauf 3 „1 aktualisiert“ → Task rot, `PIPELINE-ALARM` im Log.

Unter dem normalen Projektnamen lief der Stack noch nie (kein Volume `pgdata`).

## Current state

- Demo-Umfang fertig. `TODO.md` (von der Entwicklerin) bleibt uncommittet.
- Original-Projekt läuft parallel (`amazonaswildlifedatapipeline-*`) — nicht anfassen.

## Next session starts with

1. Nach dem Interview: BigQuery-Übung (siehe `TODO.md`), README, Vergleich mit dem Original, Punkte aus `TODO.md`.
2. Achtung: Skripte in `postgres/init/` laufen nur bei leerem Volume (`docker compose down -v` löscht die Datenbank).

## Open questions

- Grafana-Standardkonto `admin/admin` (nur lokal).
- Entwicklerin möchte Erklärungen sehr einfach; bei jeder Datei Ort + Stufe nennen.
