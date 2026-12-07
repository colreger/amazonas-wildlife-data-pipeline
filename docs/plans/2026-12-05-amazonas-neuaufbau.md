# Implementierungsplan — Amazonas-Pipeline, Neuaufbau

Erstellt: 2026-12-05 mit `/architect`. Status: bestätigt.
Geändert: 2026-12-07 — Umfang für die Interview-Demo am 2026-12-08 gekürzt (siehe „Änderungen“).
Referenz zum Vergleich: `../Amazonas Wildlife Data Pipeline` (fertiges Projekt, dort Data Vault mit dbt).

## Was wir bauen

Eine vollständig automatisierte Datenpipeline für zwei gespeicherte GBIF-Lieferungen mit Tierbeobachtungen aus dem Bundesstaat Amazonas. Ein `docker compose up` startet Airflow, PostgreSQL und Grafana. Ein einziger Klick auf „Trigger“ in Airflow startet die ganze Kette: Datenbank prüfen (Healthcheck), beide Lieferungen archivieren und prüfen, daraus mit SQL-Tasks in Airflow ein Star Schema bauen, Datenqualität prüfen. Grafana zeigt den Mart „Beobachtungen je Art und Monat“, den Pipeline-Status pro Ladevorgang (Monitoring) und die abgewiesenen Zeilen. Die Pipeline lässt sich beliebig oft auslösen; der Datenstand ändert sich nur, wenn sich die Daten ändern.

## Änderungen am 2026-12-07

Grund: Die Stelle verlangt Airflow, nicht dbt; die Demo muss bis zum nächsten Tag laufen.

- **Kein dbt.** Airflow führt die Transformation selbst als SQL-Tasks aus.
- **Star Schema statt Data Vault.** `dim_species`, `fct_observations`, View `mart_species_month`. Geänderte Beobachtungen werden in `fct_observations` aktualisiert; die alte Fassung bleibt in `raw` erhalten. Data Vault zeigt das Original-Projekt.
- **Neu: rudimentärer Healthcheck** (erster Task prüft PostgreSQL, mit Wiederholungen) und **rudimentäres Monitoring** (`on_failure_callback` schreibt eine Fehlermeldung ins Log; Grafana-Feld „Pipeline-Status“ aus `load_summary`).
- **Gestrichen:** Versionierungstest mit künstlicher Korrekturlieferung (alter Schritt 8), `dim_date`, README-Vergleich (nach dem Interview).
- Bereich `vault` bleibt leer angelegt (für später).

## Out of scope

- Zeitplan und regelmäßige Läufe
- Live-Abruf von der GBIF-API
- dbt, Cosmos, Data Vault im Neuaufbau
- Betrieb in der Cloud oder auf einem Server, CI/CD
- Demo-Korrekturen in den echten Daten
- Benachrichtigungen per Mail/Slack

## Begriffe

- **Lieferung:** eine JSON-Datei mit Beobachtungen (Snapshot und Folgelieferung).
- **Ladevorgang:** eine Verarbeitung einer Lieferung, mit eigener Ladekennung (`load_id`). Jeder Trigger erzeugt neue Ladevorgänge.
- **Beobachtung:** eine Zeile mit eindeutiger GBIF-ID. Ausdrücklich keine Anzahl verschiedener Tiere.
- **Idempotent:** Wiederholtes Auslösen verändert `fct_observations` und den Mart nicht, solange die Daten gleich bleiben.

## Entscheidungen

1. **Alles in Docker Compose** (Airflow 3 standalone mit LocalExecutor, PostgreSQL, Grafana).
2. **Eine PostgreSQL-Instanz** mit den Bereichen `raw`, `vault` (vorerst leer), `analytics`; Airflow-Verwaltungsdaten getrennt; Grafana liest mit `grafana_reader` nur `analytics`.
3. **`raw` ist das Archiv:** `raw.load_runs` und `raw.delivery_rows` speichern jede Zeile unverändert mit Ladekennung, Prüfergebnis und Prüfwert (Hash); nur anhängen.
4. **Star Schema in `analytics`:** `dim_species`, `fct_observations` (aktueller Stand je GBIF-ID), View `mart_species_month`, Tabelle `load_summary` (neu, unverändert, aktualisiert, abgewiesen pro Ladevorgang), View `rejected_rows`.
5. **Jeder Trigger verarbeitet alle Lieferungen erneut** mit neuer Ladekennung; die Idempotenz ist damit sichtbar.
6. **Transformation als SQL-Tasks in Airflow**, Datenqualität mit Airflow-Prüfoperatoren.
7. **Grafana als einziger Ort für Ergebnisse:** Arten-Monats-Diagramm, Pipeline-Status, Tabelle der abgewiesenen Zeilen. Datenquelle und Dashboard als Dateien hinterlegt.

## Annahmen

- Der Snapshot muss genau 765 gültige Beobachtungen und 374 Arten enthalten, sonst bricht die Kette ab.
- Abgewiesen wird bei fehlender oder ungültiger GBIF-ID, leerem Artnamen, leerer Lizenz oder unlesbarem Datum. Ein fehlendes Datum ist erlaubt; solche Beobachtungen fehlen nur in der Monatsauswertung.
- Arten werden über den wissenschaftlichen Namen identifiziert.
- Airflow verbindet sich mit dem Hauptbenutzer (`AIRFLOW_CONN_AMAZONAS_DB` aus `.env`); eigene Benutzer `loader`/`dbt_runner` stehen in `TODO.md`.

## Schritte

1. **Gerüst** — erledigt (2026-12-06).
2. **Datenbank vorbereiten** — erledigt (2026-12-06).
3. **Ladeprogramm:** Lieferung einlesen, prüfen, jede Zeile mit Ladekennung in `raw` archivieren; pytest-Tests für die Prüfregeln.
4. **SQL:** Tabellen in `raw` und `analytics`, Aufbau des Star Schemas pro Ladevorgang in der richtigen Reihenfolge.
5. **DAG:** `check_postgres` → `create_tables` → `load_snapshot` → `check_snapshot` → `load_followup` → `build_star_schema` → `check_fct_columns`, `check_mart`, `check_idempotency`; `on_failure_callback` für alle Tasks.
6. **Grafana:** Datenquelle und Dashboard (drei Felder) als Dateien.
7. **Nach dem Interview:** README, Vergleich mit dem Original, Punkte aus `TODO.md`.

## So prüfen wir es

- Erster Trigger: Snapshot 765 neu; Folgelieferung 10 neu, 3 unverändert, 0 aktualisiert, 1 abgewiesen; insgesamt 775 Beobachtungen.
- Zweiter Trigger: Snapshot 0 neu, 765 unverändert; Folgelieferung 0 neu, 13 unverändert, 0 aktualisiert, 1 abgewiesen; Zeilenzahlen in `fct_observations` und Mart unverändert.
- Qualitätsprüfungen: GBIF-ID eindeutig und nicht leer; jede Beobachtung verweist auf eine existierende Art; Summe im Mart = Zahl der datierten Beobachtungen. Ein Fehler macht den Lauf rot.
- Idempotenz automatisch (`check_idempotency`, ergänzt 2026-12-07): Kommt eine Datei mit gleichem Fingerabdruck wie beim vorigen Lauf, müssen neu und aktualisiert 0 sein, sonst wird der Lauf rot.
- Healthcheck: Ist PostgreSQL gestoppt, scheitert `check_postgres` nach Wiederholungen, und nichts wird geladen.
- Grafana unter `127.0.0.1:3037` zeigt alle drei Felder ohne Anmeldung, nur lesend.

## Risiken

- Docker braucht etwa 4 GB Arbeitsspeicher.
- Wechselt die Art einer Beobachtung, zeigt `fct_observations` die neue Art; die alte steht nur noch in `raw`.
