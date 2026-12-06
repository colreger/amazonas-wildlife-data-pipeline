# Memory — Amazonas-Pipeline (Neuaufbau)

Last updated: 2026-12-06 11:15 (Europe/Berlin)

Kontext: Neuaufbau des fertigen Projekts `../Amazonas Wildlife Data Pipeline` von null, um die
Skills `/architect`, `/review`, `/recover`, `/remember` zu testen. Am Ende Vergleich mit dem Original.
Bisher in einem Claude-Chat gearbeitet; ab jetzt in Claude Code in diesem Ordner.

## What was built

- `docs/plans/2026-12-05-amazonas-neuaufbau.md` — bestätigter Plan aus `/architect` (Phase 0). Maßstab für alles.
- Schritt 1 (Gerüst) geschrieben, aber noch NICHT gestartet und NICHT reviewt:
  - `compose.yaml` — Dienste `postgres` (postgres:17), `airflow` (eigenes Image, `airflow standalone`, LocalExecutor, Port 127.0.0.1:8080), `grafana` (grafana/grafana:13.3.0, Port 127.0.0.1:3037, anonym nur lesend). Volume `pgdata`.
  - `airflow/Dockerfile` — `apache/airflow:3.4.0`; dbt in eigener venv `/opt/dbt-venv` (dbt-core 1.12.8, dbt-postgres 1.11.0).
  - `postgres/init/01-airflow-db.sh` — legt beim ersten Start Benutzer und Datenbank `airflow` an (getrennt von `amazonas`).
  - `.env` (lokal erzeugt, zufällige Werte für `POSTGRES_PASSWORD`, `AIRFLOW_DB_PASSWORD`; nicht im Repo), `.env.example`, `.gitignore`, `CLAUDE.md`.
  - `data/` — `amazon_gbif.json` (765 Zeilen), `amazon_gbif_followup.json` (14 Zeilen), `amazon_gbif.md`, unverändert aus dem Original kopiert (Byte-Vergleich ok). Zeilenformat: `[gbif_id, species, observed_on, rights_holder, license_url]`; `rights_holder` kann null sein.
  - `dags/` — leer (nur `.gitkeep`).

## Decisions made

Alle sieben Entscheidungen stehen im Plan. Kurz: alles in Docker Compose; eine PostgreSQL-Instanz mit `raw`/`vault`/`analytics`; Data Vault mit allen Versionen (Grund: Data Vault ist im Bewerbungsanschreiben genannt); Versionierung nur mit künstlicher Testlieferung im Test-Schema geprüft; jeder Trigger verarbeitet alles neu (idempotent); dbt als ein Airflow-Schritt; Ergebnisse nur in Grafana.

Zusätzlich beim Bauen: Airflow als `standalone` in einem Container (weniger Teile, weniger RAM; reicht für lokale Demo).

## Problems solved

- `pip` löst `dbt-postgres` sonst zu `dbt-core 1.13.0b1` (Beta) auf → `dbt-core==1.12.8` fest gepinnt.
- Docker Hub ist aus der Cloud-Umgebung nicht erreichbar; Versionen über PyPI und Release-Seiten geprüft (Airflow 3.4.0 vom 2026-11-06, Grafana 13.3.0).
- Git-Commits aus der Chat-Umgebung hinterlassen Sperrdateien → Git macht die Entwicklerin selbst bzw. Claude Code.

## How to run and check it

```sh
cd ~/Desktop/PROJECTS/amazonas-v2
docker compose up -d --build --wait
docker compose ps
```

Erwartet: alle drei Dienste `healthy`/`running`; http://127.0.0.1:8080 (Airflow, ohne Login, keine DAGs), http://127.0.0.1:3037 (Grafana, leer). Erster Build lädt ca. 2 GB.

## Current state

- Kein git-Repository bisher (`git init` und erster Commit stehen noch aus).
- `docker compose up` noch nie ausgeführt → Schritt 1 ungetestet.

## Next session starts with

1. `git init && git add . && git commit -m "Schritt 1: Gerüst"` (`.env` wird durch `.gitignore` ausgeschlossen — vor dem Commit mit `git status` prüfen).
2. `docker compose up -d --build --wait`, Ergebnis prüfen.
3. `/review` für Schritt 1, dann `/remember save`.
4. Danach Plan-Schritt 2: Bereiche `raw`, `vault`, `analytics` und Nur-Lese-Benutzer für Grafana.

## Open questions

- Ungeprüft, bis der Start läuft: Env-Variable `AIRFLOW__CORE__SIMPLE_AUTH_MANAGER_ALL_ADMINS` (Login abschalten) und Health-Endpunkt `/api/v2/monitor/health` in Airflow 3.4.
- Möglicher Namenskonflikt: Claude Code hat eventuell einen eigenen `/review`-Befehl; falls der Skill nicht startet, in `project-review` umbenennen.
- Entwicklerin möchte Erklärungen sehr einfach („wie für 11-Jährige“); Nebenfragen in Claude Code mit `/btw`.
