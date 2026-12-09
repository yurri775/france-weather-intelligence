FROM apache/airflow:slim-3.4.0-python3.13

RUN pip install --no-cache-dir "apache-airflow==3.4.0" "psycopg[binary]==3.3.9"

RUN python -m venv /home/airflow/dbt-venv \
    && /home/airflow/dbt-venv/bin/pip install --no-cache-dir "dbt-core==1.9.11" "dbt-postgres==1.9.1"
