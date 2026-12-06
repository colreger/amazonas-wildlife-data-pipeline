# Memory — Amazonas-Pipeline (Neuaufbau)

Last updated: 2026-12-06 (Europe/Berlin) · Branch `main` · letzter Commit `0054d42 Schritt 1: Gerüst`

Kontext: Neuaufbau des fertigen Projekts `../Amazonas Wildlife Data Pipeline` von null, um die
Skills `/architect`, `/review`, `/recover`, `/remember` zu testen. Am Ende Vergleich mit dem Original.
Gearbeitet wird in Claude Code in diesem Ordner. Ordnernamen, die vom Original abweichen, bleiben so.

## What was built

- `docs/plans/2026-12-05-amazonas-neuaufbau.md` — bestätigter Plan aus `/architect`. Maßstab für alles.
- **Schritt 1 (Gerüst): fertig, reviewt, committet.**
  - `compose.yaml` — `postgres` (postgres:17), `airflow` (eigenes Image, `airflow standalone`, LocalExecutor, 127.0.0.1:8080, ohne Login), `grafana` (grafana/grafana:13.3.0, 127.0.0.1:3037, anonym nur lesend). Volume `pgdata`.
  - `airflow/Dockerfile` — `apache/airflow:3.4.0`; dbt in eigener venv `/opt/dbt-venv` (dbt-core 1.12.8, dbt-postgres 1.11.0).
  - `postgres/init/01-airflow-db.sh` — legt beim ersten Start Benutzer und Datenbank `airflow` an (kein Superuser, getrennt von `amazonas`).
  - `.env` (lokal, nicht im Repo) enthält DB-Passwörter und die Airflow-Schlüssel `AIRFLOW_FERNET_KEY`, `AIRFLOW_JWT_SECRET`, `AIRFLOW_API_SECRET_KEY`. `.env.example` beschreibt, wie man sie erzeugt.
  - `data/` — `amazon_gbif.json` (765 Einträge), `amazon_gbif_followup.json` (14 Einträge), `amazon_gbif.md`; byte-gleich mit dem Original. Eintrag: `[gbif_id, species, observed_on, rights_holder, license_url]`; `rights_holder` kann null sein. Im Container nur lesend unter `/opt/airflow/data`.
  - `dags/` — leer (nur `.gitkeep`).

## Decisions made

- Alle sieben Plan-Entscheidungen gelten (Docker Compose; eine PostgreSQL-Instanz mit `raw`/`vault`/`analytics`; Data Vault mit allen Versionen, weil im Bewerbungsanschreiben genannt; Versionierungstest nur im Test-Schema; jeder Trigger verarbeitet alles neu; dbt als ein Airflow-Schritt; Ergebnisse nur in Grafana).
- Airflow als `standalone` in einem Container (weniger Teile, weniger RAM).
- 2026-12-06 nach `/review`: **Grafana auf Port 3037** statt 3036, weil das Original-Projekt 3036 belegt; Plan entsprechend geändert (Abschnitt „So prüfen wir es“).
- Airflow-Schlüssel fest aus `.env`, damit verschlüsselte Airflow-Daten einen Container-Neubau überstehen.
- Postgres-Healthcheck mit `pg_isready -h 127.0.0.1`, damit Airflow erst nach den Init-Skripten startet.

## Problems solved

- `pip` löst `dbt-postgres` sonst zu `dbt-core 1.13.0b1` (Beta) auf → `dbt-core==1.12.8` gepinnt.
- Offene Airflow-Fragen geklärt: `AIRFLOW__CORE__SIMPLE_AUTH_MANAGER_ALL_ADMINS` schaltet das Login ab; `/api/v2/monitor/health` funktioniert in 3.4.
- Airflow 3 führt in einem Container Aufgaben aus (Test-DAG lief „success“, auch mit Aufruf von `/opt/dbt-venv/bin/dbt`).
- `/review` heißt als Skill wirklich `review` und startet — kein Umbenennen nötig.

## How to run and check it

```sh
cd ~/Desktop/PROJECTS/amazonas-v2
docker compose up -d --build --wait
docker compose ps
```

Erwartet: alle drei Dienste `healthy`/`running`; http://127.0.0.1:8080 (Airflow), http://127.0.0.1:3037 (Grafana, leer). Erster Build ca. 5 Minuten.

Geprüft am 2026-12-06 nur unter dem Testnamen `docker compose -p amazonas-v2-review ...` (danach mit `down -v --rmi local` entfernt). Unter dem normalen Projektnamen lief der Stack noch nie; ein Volume `pgdata` existiert also noch nicht.

## Current state

- Schritt 1 abgeschlossen und committet.
- Original-Projekt läuft parallel in Docker (`amazonaswildlifedatapipeline-grafana-1` auf 3036, `...-postgres-1`) — nicht anfassen.

## Next session starts with

1. Plan-Schritt 2 mit `/architect` beginnen: Bereiche `raw`, `vault`, `analytics` und Nur-Lese-Benutzer für Grafana.
2. Achtung: Neue Skripte in `postgres/init/` laufen nur bei leerem Volume. Nach Änderungen `docker compose down -v` (löscht die Datenbank) oder die Änderung anders einspielen.
3. Danach `/review`, `/remember save`, Commit.

## Open questions

- Grafana hat noch das Standardkonto `admin/admin` (nur lokal erreichbar; eventuell in Schritt 9 festlegen).
- Entwicklerin möchte Erklärungen sehr einfach („wie für 11-Jährige“); Nebenfragen in Claude Code mit `/btw`.
