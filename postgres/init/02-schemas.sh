#!/bin/bash
# Läuft nur beim allerersten Start (leeres Datenbank-Volume).
# Legt die drei Bereiche der Pipeline an und einen Nur-Lese-Benutzer für Grafana.
#   raw       — Archiv der Lieferungen (schreibt nur das Ladeprogramm)
#   vault     — Data Vault (schreibt nur dbt)
#   analytics — aktueller Stand und Mart (schreibt nur dbt, liest Grafana)
set -euo pipefail

psql -v ON_ERROR_STOP=1 -v pw="$GRAFANA_DB_PASSWORD" \
     --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<'EOSQL'
CREATE SCHEMA raw;
CREATE SCHEMA vault;
CREATE SCHEMA analytics;

-- Grafana: darf nur analytics lesen, sonst nichts.
CREATE USER grafana_reader WITH PASSWORD :'pw';
ALTER ROLE grafana_reader SET default_transaction_read_only = on;
GRANT USAGE ON SCHEMA analytics TO grafana_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA analytics TO grafana_reader;
-- Auch Tabellen und Views, die dbt später als dieser Benutzer anlegt, werden automatisch lesbar.
ALTER DEFAULT PRIVILEGES IN SCHEMA analytics
  GRANT SELECT ON TABLES TO grafana_reader;

-- Die Airflow-Datenbank ist nur für Airflow selbst.
REVOKE CONNECT ON DATABASE airflow FROM PUBLIC;
EOSQL
