FROM apache/airflow:3.4.0

# dbt bekommt eine eigene Python-Umgebung, damit seine Abhängigkeiten
# nicht mit denen von Airflow kollidieren. Aufruf: /opt/dbt-venv/bin/dbt
USER root
RUN python -m venv /opt/dbt-venv \
 && /opt/dbt-venv/bin/pip install --no-cache-dir dbt-core==1.12.8 dbt-postgres==1.11.0 \
 && chown -R airflow:0 /opt/dbt-venv
USER airflow

RUN /opt/dbt-venv/bin/dbt --version
