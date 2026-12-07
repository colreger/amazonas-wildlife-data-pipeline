-- Legt alle Tabellen und Views an, falls sie fehlen. Mehrfach ausführbar (idempotent).

-- ===== raw: Archiv, nur anhängen =====
CREATE TABLE IF NOT EXISTS raw.load_runs (
    load_id      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    delivery     TEXT        NOT NULL,          -- 'snapshot' oder 'followup'
    file_name    TEXT        NOT NULL,
    file_sha256  TEXT        NOT NULL,
    row_count    INTEGER     NOT NULL,
    loaded_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS raw.delivery_rows (
    load_id        BIGINT  NOT NULL REFERENCES raw.load_runs (load_id),
    row_num        INTEGER NOT NULL,
    raw_row        JSONB   NOT NULL,             -- Zeile genau wie geliefert
    gbif_id        BIGINT,                       -- nur bei gültigen Zeilen gefüllt
    species        TEXT,
    observed_on    DATE,
    rights_holder  TEXT,
    license_url    TEXT,
    is_valid       BOOLEAN NOT NULL,
    reject_reason  TEXT,
    row_hash       TEXT,
    PRIMARY KEY (load_id, row_num)
);

-- ===== analytics: Star Schema =====
CREATE TABLE IF NOT EXISTS analytics.dim_species (
    species_key      INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    scientific_name  TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS analytics.fct_observations (
    gbif_id               BIGINT  PRIMARY KEY,
    species_key           INTEGER NOT NULL REFERENCES analytics.dim_species (species_key),
    observed_on           DATE,
    observed_month        DATE GENERATED ALWAYS AS (date_trunc('month', observed_on::timestamp)::date) STORED,
    rights_holder         TEXT,
    license_url           TEXT    NOT NULL,
    row_hash              TEXT    NOT NULL,
    first_load_id         BIGINT  NOT NULL,      -- in welchem Ladevorgang zuerst gesehen
    last_changed_load_id  BIGINT  NOT NULL       -- in welchem Ladevorgang zuletzt geändert
);

-- Monitoring: eine Zeile pro Ladevorgang
CREATE TABLE IF NOT EXISTS analytics.load_summary (
    load_id      BIGINT PRIMARY KEY,
    delivery     TEXT        NOT NULL,
    loaded_at    TIMESTAMPTZ NOT NULL,
    rows_total   INTEGER NOT NULL,
    rows_new     INTEGER NOT NULL,
    rows_unchanged INTEGER NOT NULL,
    rows_updated INTEGER NOT NULL,
    rows_rejected INTEGER NOT NULL,
    built_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE OR REPLACE VIEW analytics.mart_species_month AS
SELECT d.scientific_name AS species,
       f.observed_month  AS month,
       count(*)          AS observations
FROM analytics.fct_observations f
JOIN analytics.dim_species d USING (species_key)
WHERE f.observed_month IS NOT NULL
GROUP BY 1, 2;

-- Abgewiesene Zeilen für Grafana (Grafana darf raw selbst nicht lesen;
-- die View läuft mit den Rechten ihres Eigentümers).
CREATE OR REPLACE VIEW analytics.rejected_rows AS
SELECT r.load_id, l.delivery, l.loaded_at, r.row_num, r.reject_reason, r.raw_row::text AS raw_row
FROM raw.delivery_rows r
JOIN raw.load_runs l USING (load_id)
WHERE NOT r.is_valid;
