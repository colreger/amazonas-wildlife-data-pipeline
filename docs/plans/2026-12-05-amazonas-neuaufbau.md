# Implementierungsplan — Amazonas-Pipeline, Neuaufbau

Erstellt: 2026-12-05 mit `/architect`. Status: bestätigt.
Referenz zum Vergleich: `../Amazonas Wildlife Data Pipeline` (fertiges Projekt).

## Was wir bauen

Eine vollständig automatisierte Datenpipeline für zwei gespeicherte GBIF-Lieferungen mit Tierbeobachtungen aus dem Bundesstaat Amazonas. Ein `docker compose up` startet Airflow, PostgreSQL und Grafana. Ein einziger Klick auf „Trigger“ in Airflow startet die ganze Kette: beide Lieferungen archivieren und prüfen, daraus mit dbt ein Data Vault bauen, das Änderungen als Versionen aufbewahrt, daraus einen Data Mart „Beobachtungen je Art und Monat“ ableiten. Grafana zeigt den Mart, die Zählung pro Lauf und die abgewiesenen Zeilen. Die Pipeline lässt sich beliebig oft auslösen; der Datenstand ändert sich nur, wenn sich die Daten ändern.

## Out of scope

- Zeitplan und regelmäßige Läufe
- Live-Abruf von der GBIF-API
- Cosmos (dbt-Modelle als einzelne Airflow-Schritte); später nachrüstbar
- Betrieb in der Cloud oder auf einem Server, CI/CD
- Demo-Korrekturen in den echten Daten

## Begriffe

- **Lieferung:** eine JSON-Datei mit Beobachtungen (Snapshot und Folgelieferung).
- **Ladevorgang:** eine Verarbeitung einer Lieferung, mit eigener Ladekennung. Jeder Trigger erzeugt neue Ladevorgänge.
- **Beobachtung:** eine Zeile mit eindeutiger GBIF-ID. Ausdrücklich keine Anzahl verschiedener Tiere.
- **Version:** ein neuer Satelliten-Eintrag; entsteht nur, wenn sich die beschreibenden Werte einer Beobachtung tatsächlich ändern.
- **Idempotent:** Wiederholtes Auslösen verändert Vault und Mart nicht, solange die Daten gleich bleiben.

## Entscheidungen

1. **Alles in Docker Compose** (Airflow 3 mit LocalExecutor, PostgreSQL, Grafana): läuft auf jedem Rechner gleich, für Dritte nachvollziehbar.
2. **Eine PostgreSQL-Instanz** mit den Bereichen `raw`, `vault`, `analytics`; die Verwaltungsdatenbank von Airflow getrennt davon; Grafana liest mit einem Nur-Lese-Benutzer. Die Kopierschritte zwischen SQLite, DuckDB und PostgreSQL entfallen.
3. **Data Vault mit allen Versionen:** `raw.delivery_rows` archiviert jede Zeile unverändert (nur anhängen). dbt baut daraus Hubs (Beobachtung, Art), einen Link und einen Satelliten mit Prüfwert (Hash).
4. **Versionierung wird getestet** mit einer künstlichen Korrekturlieferung, nur in einem Test-Schema. Das Dashboard zeigt ausschließlich echte Daten.
5. **Jeder Trigger verarbeitet alle Lieferungen erneut** mit neuer Ladekennung; die Idempotenz ist damit sichtbar und überprüfbar.
6. **dbt als ein Airflow-Schritt** (`dbt build`).
7. **Grafana als einziger Ort für Ergebnisse:** Arten-Monats-Diagramm, `load_summary` (neu, unverändert, aktualisiert, abgewiesen pro Ladevorgang), Tabelle der abgewiesenen Zeilen mit Grund.

## Annahmen (nicht ausdrücklich besprochen)

- Der Snapshot muss genau 765 Beobachtungen und 374 Arten enthalten, sonst bricht die Kette ab.
- Abgewiesen wird bei fehlender oder ungültiger GBIF-ID, leerem Artnamen, leerer Lizenz oder unlesbarem Datum. Ein fehlendes Datum ist erlaubt; solche Beobachtungen fehlen nur in der Monatsauswertung.
- Arten werden über den wissenschaftlichen Namen identifiziert (die Quelle liefert keine stabilen Taxon-IDs).
- Zugangsdaten stehen in `.env` (nicht im Repository); ins Repository kommt `.env.example`.

## Schritte

Nach jedem Schritt: `/review`, dann `/remember save`.

1. **Gerüst:** git, `CLAUDE.md`, `.env.example`, `compose.yaml` mit Airflow (eigenes Image inkl. dbt-postgres), PostgreSQL, Grafana. Ziel: `docker compose up` läuft, Airflow-Oberfläche erreichbar.
2. **Datenbank vorbereiten:** Bereiche `raw`, `vault`, `analytics`; Nur-Lese-Benutzer für Grafana.
3. **Ladeprogramm:** Lieferung einlesen, jede Zeile mit Ladekennung archivieren, prüfen, Ablehnungsgrund festhalten; pytest-Tests.
4. **DAG, erster Teil:** PostgreSQL erreichbar? → Snapshot laden → Prüfung 765/374 → Folgelieferung laden.
5. **dbt-Vault:** Hubs, Link, Satellit (nur ergänzen); mehrere Ladevorgänge pro Lauf in der richtigen Reihenfolge.
6. **dbt-Auswertung:** aktueller Stand je Beobachtung → `fct_observations` → `mart_species_month`; `load_summary`; Tests.
7. **DAG, zweiter Teil:** `dbt build` als letzter Schritt; ein fehlgeschlagener Test macht den Lauf rot.
8. **Versionierungstest** mit künstlicher Korrekturlieferung im Test-Schema.
9. **Grafana:** Datenquelle und Dashboard als Dateien hinterlegt (automatische Einrichtung), drei Felder.
10. **README** und Vergleich mit dem fertigen Projekt.

## So prüfen wir es

- Erster Trigger: Snapshot 765 neu; Folgelieferung 10 neu, 3 unverändert, 0 aktualisiert, 1 abgewiesen; insgesamt 775 Beobachtungen.
- Zweiter Trigger: Snapshot 0 neu, 765 unverändert; Folgelieferung 0 neu, 13 unverändert, 0 aktualisiert, 1 abgewiesen; Zeilenzahlen in Vault und Mart unverändert.
- dbt-Tests: Schlüssel eindeutig und nicht leer; jede Beobachtung verweist auf eine existierende Art; Summe im Mart = Zahl der datierten Beobachtungen.
- Versionierungstest: Nach der Korrektur hat die geänderte Beobachtung zwei Versionen, der Mart nutzt die neue.
- Grafana unter `127.0.0.1:3037` zeigt alle drei Felder ohne Anmeldung, nur lesend.
  (Geändert am 2026-12-06 nach `/review` von Schritt 1: Port 3036 belegt das Original-Projekt;
  ein eigener Port erlaubt, beide gleichzeitig laufen zu lassen.)

## Risiken und offene Fragen

- Docker braucht etwa 4 GB Arbeitsspeicher.
- Data Vault in dbt ist der anspruchsvollste Teil, besonders mehrere Ladevorgänge in einem Lauf korrekt zu versionieren.
- Wechselt die Art einer Beobachtung, entsteht ein neuer Link; der alte bleibt stehen. Umgang im Mart wird in Schritt 6 geklärt.
