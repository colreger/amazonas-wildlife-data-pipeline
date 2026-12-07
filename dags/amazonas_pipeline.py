"""Amazonas-Pipeline: ein Trigger lädt beide GBIF-Lieferungen, baut das Star Schema und prüft es.

check_postgres → create_tables → load_snapshot → check_snapshot → load_followup
    → build_star_schema → [check_fct_columns, check_mart, check_idempotency]
"""
from __future__ import annotations

import logging
from datetime import timedelta
from pathlib import Path

import pendulum
from airflow.providers.common.sql.operators.sql import (
    SQLCheckOperator,
    SQLColumnCheckOperator,
    SQLExecuteQueryOperator,
)
from airflow.providers.postgres.hooks.postgres import PostgresHook
from airflow.sdk import chain, dag, task

from amazonas.load import load_delivery

CONN_ID = "amazonas_db"  # kommt aus AIRFLOW_CONN_AMAZONAS_DB (compose.yaml / .env)
DATA_DIR = Path("/opt/airflow/data")
SQL_DIR = Path(__file__).parent / "sql"

log = logging.getLogger(__name__)


def alert_on_failure(context) -> None:
    """Monitoring (rudimentär): jeder fehlgeschlagene Task schreibt eine gut auffindbare Meldung ins Log.
    Hier könnte später eine Mail oder Slack-Nachricht hin."""
    ti = context["ti"]
    log.error(
        "PIPELINE-ALARM dag=%s task=%s run=%s versuch=%s fehler=%r",
        ti.dag_id, ti.task_id, ti.run_id, ti.try_number, context.get("exception"),
    )


@dag(
    dag_id="amazonas_pipeline",
    schedule=None,  # nur per Trigger
    start_date=pendulum.datetime(2026, 1, 1, tz="Europe/Berlin"),
    catchup=False,
    max_active_runs=1,  # nie zwei Läufe gleichzeitig
    template_searchpath=[str(SQL_DIR)],
    default_args={"on_failure_callback": alert_on_failure},
    tags=["amazonas", "gbif"],
    doc_md=__doc__,
)
def amazonas_pipeline():

    @task(retries=3, retry_delay=timedelta(seconds=10))
    def check_postgres() -> str:
        """Healthcheck: Ist die Datenbank erreichbar? Sonst nach 3 Wiederholungen rot, nichts wird geladen."""
        version = PostgresHook(postgres_conn_id=CONN_ID).get_first("SELECT version()")[0]
        log.info("PostgreSQL erreichbar: %s", version)
        return version

    create_tables = SQLExecuteQueryOperator(
        task_id="create_tables", conn_id=CONN_ID, sql="create_tables.sql"
    )

    @task
    def load_snapshot() -> dict:
        conn = PostgresHook(postgres_conn_id=CONN_ID).get_conn()
        try:
            return load_delivery(conn, DATA_DIR / "amazon_gbif.json", "snapshot")
        finally:
            conn.close()

    # Bricht ab, wenn der Snapshot nicht genau 765 Beobachtungen und 374 Arten hat.
    check_snapshot = SQLCheckOperator(
        task_id="check_snapshot",
        conn_id=CONN_ID,
        sql="""
            SELECT count(DISTINCT gbif_id) = 765 AS observations_765,
                   count(DISTINCT species) = 374 AS species_374
            FROM raw.delivery_rows
            WHERE is_valid
              AND load_id = {{ ti.xcom_pull(task_ids='load_snapshot')['load_id'] }}
        """,
    )

    @task
    def load_followup() -> dict:
        conn = PostgresHook(postgres_conn_id=CONN_ID).get_conn()
        try:
            return load_delivery(conn, DATA_DIR / "amazon_gbif_followup.json", "followup")
        finally:
            conn.close()

    @task
    def build_star_schema() -> list[dict]:
        """Verarbeitet jeden noch offenen Ladevorgang in Reihenfolge, jeden in einer eigenen Transaktion."""
        hook = PostgresHook(postgres_conn_id=CONN_ID)
        # Einzelne Befehle: psycopg 3 erlaubt nicht mehrere Befehle mit Parametern in einem Aufruf.
        statements = [
            stmt for stmt in (SQL_DIR / "build_star_schema.sql").read_text().split(";")
            if any(line.strip() and not line.strip().startswith("--") for line in stmt.splitlines())
        ]
        pending = [r[0] for r in hook.get_records(
            """SELECT load_id FROM raw.load_runs
               WHERE load_id NOT IN (SELECT load_id FROM analytics.load_summary)
               ORDER BY load_id"""
        )]
        conn = hook.get_conn()
        summaries = []
        try:
            for load_id in pending:
                try:  # ein Ladevorgang = eine Transaktion
                    with conn.cursor() as cur:
                        for stmt in statements:
                            cur.execute(stmt, {"load_id": load_id})
                        cur.execute(
                            """SELECT load_id, delivery, rows_new, rows_unchanged, rows_updated, rows_rejected
                               FROM analytics.load_summary WHERE load_id = %s""",
                            (load_id,),
                        )
                        cols = [c[0] for c in cur.description]
                        summary = dict(zip(cols, cur.fetchone()))
                    conn.commit()
                except Exception:
                    conn.rollback()
                    raise
                log.info("Ladevorgang verarbeitet: %s", summary)
                summaries.append(summary)
        finally:
            conn.close()
        return summaries

    # Datenqualität: GBIF-ID eindeutig und nie leer, jede Beobachtung hat eine Art.
    check_fct_columns = SQLColumnCheckOperator(
        task_id="check_fct_columns",
        conn_id=CONN_ID,
        table="analytics.fct_observations",
        column_mapping={
            "gbif_id": {"null_check": {"equal_to": 0}, "unique_check": {"equal_to": 0}},
            "species_key": {"null_check": {"equal_to": 0}},
        },
    )

    # Datenqualität: Mart-Summe = datierte Beobachtungen; keine Beobachtung ohne Art in der Dimension.
    check_mart = SQLCheckOperator(
        task_id="check_mart",
        conn_id=CONN_ID,
        sql="""
            SELECT
              (SELECT coalesce(sum(observations), 0) FROM analytics.mart_species_month)
                = (SELECT count(*) FROM analytics.fct_observations WHERE observed_on IS NOT NULL)
                AS mart_sum_matches,
              NOT EXISTS (
                SELECT 1 FROM analytics.fct_observations f
                LEFT JOIN analytics.dim_species d USING (species_key)
                WHERE d.species_key IS NULL
              ) AS every_observation_has_species
        """,
    )

    # Idempotenz: Kam eine Datei unverändert noch einmal (gleicher Datei-Fingerabdruck wie beim
    # vorigen Mal), darf sie nichts Neues und nichts Geändertes bringen. Sonst wird der Lauf rot.
    # Beim allerersten Lauf gibt es kein "voriges Mal" → Prüfung gilt als bestanden.
    check_idempotency = SQLCheckOperator(
        task_id="check_idempotency",
        conn_id=CONN_ID,
        sql="""
            WITH runs AS (
              SELECT load_id, delivery, file_sha256,
                     lag(file_sha256) OVER (PARTITION BY delivery ORDER BY load_id) AS previous_sha256,
                     row_number()     OVER (PARTITION BY delivery ORDER BY load_id DESC) AS newest_first
              FROM raw.load_runs
            )
            SELECT coalesce(bool_and(s.rows_new = 0 AND s.rows_updated = 0), true)
                   AS same_file_changes_nothing
            FROM runs r
            JOIN analytics.load_summary s USING (load_id)
            WHERE r.newest_first = 1
              AND r.file_sha256 = r.previous_sha256
        """,
    )

    chain(
        check_postgres(),
        create_tables,
        load_snapshot(),
        check_snapshot,
        load_followup(),
        build_star_schema(),
        [check_fct_columns, check_mart, check_idempotency],
    )


amazonas_pipeline()
