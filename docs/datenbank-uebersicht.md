# Datenbank-Übersicht — Amazonas-Pipeline (Neuaufbau)

Stand: 2026-12-07. Geprüft gegen die laufende Datenbank.

## Das große Bild: ein Schrank mit drei Fächern

```
PostgreSQL (Container "postgres")
│
├── Datenbank "postgres"   → Standard von Postgres, wird nicht benutzt
├── Datenbank "airflow"    → Notizbuch von Airflow (Läufe, Tasks, Logs-Verweise)
└── Datenbank "amazonas"   → unsere Daten
     │
     ├── Schema raw        (Lager, nur dazulegen)
     │    ├── load_runs         Eingangsbuch: 1 Zeile pro Paket (Lieferung)
     │    └── delivery_rows     Inhalt: jede Zeile aus jedem Paket
     │
     ├── Schema vault      (leer, für später)
     │
     └── Schema analytics  (fertig sortiert, Star Schema)
          ├── dim_species          Dimension: 1 Zeile pro Art
          ├── fct_observations     Fakt: 1 Zeile pro Beobachtung
          ├── load_summary         Monitoring: Zeugnis pro Ladevorgang
          ├── mart_species_month   View: Beobachtungen je Art und Monat
          └── rejected_rows        View: abgewiesene Zeilen mit Grund
```

- **Datenbank** = ein Teil des Schranks. **Schema** = eine Schublade darin.
- **Tabelle** speichert Daten. **View (Ansicht)** rechnet jedes Mal neu aus — wie ein Fenster auf andere Tabellen.

Datenfluss: `raw` → `analytics` → Grafana.

## Tabellen im Einzelnen

### raw.load_runs — Eingangsbuch

Eine Zeile pro angekommener Lieferung. Jeder Trigger erzeugt zwei neue Zeilen (Snapshot + Folgelieferung).

| Spalte | Bedeutung |
|---|---|
| `load_id` | Nummer des Ladevorgangs (Schlüssel) |
| `delivery` | `snapshot` oder `followup` |
| `file_name`, `file_sha256` | welche Datei, mit Fingerabdruck der ganzen Datei |
| `row_count` | wie viele Zeilen drin waren |
| `loaded_at` | wann geladen |

### raw.delivery_rows — Inhalt der Lieferungen

Jede Zeile genau wie geliefert, plus Prüfergebnis. Wird nur ergänzt, nie geändert.

| Spalte | Bedeutung |
|---|---|
| `load_id`, `row_num` | aus welcher Lieferung, welche Zeile (zusammen der Schlüssel) |
| `raw_row` | die Originalzeile als JSON |
| `gbif_id`, `species`, `observed_on`, `rights_holder`, `license_url` | die Werte (nur bei gültigen Zeilen gefüllt) |
| `is_valid`, `reject_reason` | gültig? Wenn nein: warum |
| `row_hash` | Fingerabdruck der Werte — gleich = unverändert |

### analytics.dim_species — Dimension „Art“

| Spalte | Bedeutung |
|---|---|
| `species_key` | Nummer der Art (Schlüssel) |
| `scientific_name` | wissenschaftlicher Name, eindeutig |

### analytics.fct_observations — Fakt „Beobachtung“

Aktueller Stand jeder Beobachtung. Neue werden eingefügt, geänderte aktualisiert, unveränderte nicht angefasst.

| Spalte | Bedeutung |
|---|---|
| `gbif_id` | GBIF-Nummer der Beobachtung (Schlüssel) |
| `species_key` | zeigt auf `dim_species` |
| `observed_on`, `observed_month` | Datum und Monat |
| `rights_holder`, `license_url` | Urheber und Lizenz |
| `row_hash` | Fingerabdruck zum Erkennen von Änderungen |
| `first_load_id`, `last_changed_load_id` | in welchem Ladevorgang zuerst gesehen / zuletzt geändert |

### analytics.load_summary — Monitoring

Eine Zeile pro Ladevorgang: `rows_total`, `rows_new`, `rows_unchanged`, `rows_updated`, `rows_rejected`, `loaded_at`, `built_at`.

### analytics.mart_species_month — View

`species`, `month`, `observations`: Zahl der Beobachtungen je Art und Monat (ohne Beobachtungen ohne Datum).

### analytics.rejected_rows — View

Abgewiesene Zeilen aus `raw` mit Lieferung, Zeilennummer, Grund und Originalzeile. Damit kann Grafana sie zeigen, ohne `raw` lesen zu dürfen.

## Wer darf was?

| Benutzer | Darf |
|---|---|
| Hauptbenutzer (`POSTGRES_USER`, von den Airflow-Tasks benutzt) | alles in `amazonas` |
| `airflow` | nur die Datenbank `airflow` |
| `grafana_reader` (Grafana) | nur **lesen** in `analytics` |

## Wo das festgelegt ist

| Was | Datei | Stufe |
|---|---|---|
| Datenbank und Benutzer `airflow` | `postgres/init/01-airflow-db.sh` | DB-Setup (beim ersten Start) |
| Schemas `raw`, `vault`, `analytics`; `grafana_reader` | `postgres/init/02-schemas.sh` | DB-Setup (beim ersten Start) |
| Alle Tabellen und Views | `dags/sql/create_tables.sql` | DB-Setup (Task `create_tables`) |
| `raw` befüllen | `dags/amazonas/load.py` | Laden (Tasks `load_snapshot`, `load_followup`) |
| `analytics` befüllen | `dags/sql/build_star_schema.sql` | Star Schema (Task `build_star_schema`) |

## Selbst nachschauen

```sh
cd ~/Desktop/PROJECTS/amazonas-v2
docker compose exec postgres sh -c 'psql -U "$POSTGRES_USER" -d amazonas -c "\dt raw.*" -c "\dt analytics.*" -c "\dv analytics.*"'
```

`\dt` zeigt Tabellen, `\dv` zeigt Views.
