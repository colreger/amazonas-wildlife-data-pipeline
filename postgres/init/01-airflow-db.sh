#!/bin/bash
# Läuft nur beim allerersten Start (leeres Datenbank-Volume).
# Legt eine eigene Datenbank für die Verwaltungsdaten von Airflow an,
# getrennt von den Projektdaten in der Datenbank "amazonas".
set -euo pipefail

psql -v ON_ERROR_STOP=1 -v pw="$AIRFLOW_DB_PASSWORD" \
     --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<'EOSQL'
CREATE USER airflow WITH PASSWORD :'pw';
CREATE DATABASE airflow OWNER airflow;
EOSQL
