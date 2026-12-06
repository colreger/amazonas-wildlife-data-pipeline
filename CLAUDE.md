# Amazonas-Pipeline (Neuaufbau)

Automatisierte Datenpipeline für zwei gespeicherte GBIF-Lieferungen mit Tierbeobachtungen
aus dem Bundesstaat Amazonas. Ein Trigger in Airflow lädt, archiviert und prüft die
Lieferungen, dbt baut ein Data Vault und daraus einen Data Mart, Grafana zeigt das Ergebnis.

Der bestätigte Plan: `docs/plans/2026-12-05-amazonas-neuaufbau.md`. Er ist der Maßstab
für jede Änderung. Abweichungen vom Plan erst mit der Entwicklerin besprechen.

## Arbeitsweise

- Neue Arbeit beginnt mit `/architect`, nach jedem Schritt folgen `/review` und `/remember save`.
- Eine Sitzung beginnt mit `/remember restore`.
- Antworten auf Deutsch, einfach erklärt. Code, Tabellen- und Spaltennamen auf Englisch.

## Architektur und Grenzen

- Alles läuft in Docker Compose: `postgres`, `airflow`, `grafana`.
- PostgreSQL, Datenbank `amazonas`, getrennte Bereiche:
  - `raw` — nur das Ladeprogramm schreibt hier; Archiv wird nur ergänzt, nie überschrieben
  - `vault` — nur dbt; Hubs, Links, Satelliten; nur ergänzen
  - `analytics` — nur dbt; aktueller Stand, fct, mart, load_summary
- Airflow-Verwaltungsdaten liegen in der eigenen Datenbank `airflow`.
- Grafana liest nur `analytics` und nur mit einem Nur-Lese-Benutzer.
- dbt läuft in Airflow als ein Schritt mit `/opt/dbt-venv/bin/dbt build`.
- Die Pipeline muss idempotent sein: wiederholtes Auslösen ändert Vault und Mart nicht.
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
