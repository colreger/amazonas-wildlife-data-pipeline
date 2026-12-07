# Amazonas-Pipeline (Neuaufbau)

Automatisierte Datenpipeline für zwei gespeicherte GBIF-Lieferungen mit Tierbeobachtungen
aus dem Bundesstaat Amazonas. Ein Trigger in Airflow lädt, archiviert und prüft die
Lieferungen, SQL-Tasks in Airflow bauen ein Star Schema und einen Data Mart, Grafana zeigt
das Ergebnis und den Pipeline-Status. (Kein dbt, kein Data Vault — Änderung vom 2026-12-07.)

Der bestätigte Plan: `docs/plans/2026-12-05-amazonas-neuaufbau.md`. Er ist der Maßstab
für jede Änderung. Abweichungen vom Plan erst mit der Entwicklerin besprechen.

## Arbeitsweise

- Neue Arbeit beginnt mit `/architect`, nach jedem Schritt folgen `/review` und `/remember save`.
- Bei jeder erwähnten Datei Ort (Link) und Pipeline-Stufe nennen.
- Eine Sitzung beginnt mit `/remember restore`.
- Antworten auf Deutsch, einfach erklärt. Code, Tabellen- und Spaltennamen auf Englisch.

## Architektur und Grenzen

- Alles läuft in Docker Compose: `postgres`, `airflow`, `grafana`.
- PostgreSQL, Datenbank `amazonas`, getrennte Bereiche:
  - `raw` — nur das Ladeprogramm schreibt hier; Archiv wird nur ergänzt, nie überschrieben
  - `vault` — vorerst leer (für später)
  - `analytics` — nur die SQL-Tasks des DAG; `dim_species`, `fct_observations`, `mart_species_month`, `load_summary`, `rejected_rows`
- Airflow-Verwaltungsdaten liegen in der eigenen Datenbank `airflow`.
- Grafana liest nur `analytics` und nur mit einem Nur-Lese-Benutzer.
- DAG-Code in `dags/`, SQL-Dateien in `dags/sql/`, Ladeprogramm in `dags/amazonas/`, Tests in `tests/`.
- Die Pipeline muss idempotent sein: wiederholtes Auslösen ändert `fct_observations` und Mart nicht.
- Echte Daten liegen in `data/` und werden nie verändert. Künstliche Testdaten nur in `tests/fixtures/`.

## Befehle

```sh
docker compose up -d --build --wait   # starten
docker compose ps                     # Status
docker compose logs airflow           # Logs
docker compose down                   # stoppen (Daten bleiben)
docker compose down -v                # alles zurücksetzen
```

- Airflow: http://127.0.0.1:8080
- Grafana: http://127.0.0.1:3037

## Sicherheit

Passwörter nur in `.env` (nicht im Repository). Nie Passwörter in Code, Logs oder `memory.md`.
