-- Baut das Star Schema für EINEN Ladevorgang (%(load_id)s) — in einer Transaktion.
-- Wird für jeden noch nicht verarbeiteten Ladevorgang in Reihenfolge der load_id aufgerufen.

-- 1. Gültige Zeilen dieses Ladevorgangs (bei doppelter GBIF-ID gilt die letzte Zeile)
CREATE TEMP TABLE batch ON COMMIT DROP AS
SELECT DISTINCT ON (gbif_id) *
FROM raw.delivery_rows
WHERE load_id = %(load_id)s AND is_valid
ORDER BY gbif_id, row_num DESC;

-- 2. Monitoring-Zahlen: Vergleich mit dem Stand VOR diesem Ladevorgang
INSERT INTO analytics.load_summary
    (load_id, delivery, loaded_at, rows_total, rows_new, rows_unchanged, rows_updated, rows_rejected)
SELECT l.load_id, l.delivery, l.loaded_at, l.row_count,
       -- count(b.gbif_id) statt count(*): eine leere Lieferung zählt 0, nicht 1
       count(b.gbif_id) FILTER (WHERE f.gbif_id IS NULL),
       count(b.gbif_id) FILTER (WHERE f.row_hash = b.row_hash),
       count(b.gbif_id) FILTER (WHERE f.row_hash <> b.row_hash),
       (SELECT count(*) FROM raw.delivery_rows WHERE load_id = l.load_id AND NOT is_valid)
FROM raw.load_runs l
LEFT JOIN batch b ON true
LEFT JOIN analytics.fct_observations f ON f.gbif_id = b.gbif_id
WHERE l.load_id = %(load_id)s
GROUP BY l.load_id, l.delivery, l.loaded_at, l.row_count;

-- 3. Neue Arten in die Dimension
INSERT INTO analytics.dim_species (scientific_name)
SELECT DISTINCT species FROM batch
ON CONFLICT (scientific_name) DO NOTHING;

-- 4. Fakten: neue einfügen, geänderte aktualisieren, unveränderte nicht anfassen
INSERT INTO analytics.fct_observations
    (gbif_id, species_key, observed_on, rights_holder, license_url, row_hash, first_load_id, last_changed_load_id)
SELECT b.gbif_id, d.species_key, b.observed_on, b.rights_holder, b.license_url, b.row_hash,
       b.load_id, b.load_id
FROM batch b
JOIN analytics.dim_species d ON d.scientific_name = b.species
ON CONFLICT (gbif_id) DO UPDATE
SET species_key          = EXCLUDED.species_key,
    observed_on          = EXCLUDED.observed_on,
    rights_holder        = EXCLUDED.rights_holder,
    license_url          = EXCLUDED.license_url,
    row_hash             = EXCLUDED.row_hash,
    last_changed_load_id = EXCLUDED.last_changed_load_id
WHERE analytics.fct_observations.row_hash <> EXCLUDED.row_hash;
