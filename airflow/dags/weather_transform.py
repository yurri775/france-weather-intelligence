"""Run dbt in the dedicated environment of the Airflow scheduler."""

import logging
import os
import subprocess
from tempfile import TemporaryDirectory

from airflow.sdk import get_current_context

LOG = logging.getLogger(__name__)
DBT = "/home/airflow/dbt-venv/bin/dbt"
DBT_PROJECT = "/opt/weather/dbt"


def run_dbt(*args: str) -> None:
    with TemporaryDirectory(prefix="weather-dbt-") as directory:
        environment = os.environ | {
            "DBT_PROFILES_DIR": DBT_PROJECT,
            "DBT_LOG_PATH": directory + "/logs",
            "DBT_TARGET_PATH": directory + "/target",
        }
        subprocess.run(
            [DBT, *args],
            cwd=DBT_PROJECT,
            env=environment,
            check=True,
            timeout=75,
        )


def build_weather_models(ingestion_run_id: str) -> str:
    LOG.info("Building weather models for ingestion run %s", ingestion_run_id)
    run_dbt("run")
    return ingestion_run_id


def validate_weather_models(ingestion_run_id: str) -> str:
    LOG.info("Validating weather models for ingestion run %s", ingestion_run_id)
    try:
        run_dbt("source", "freshness")
        run_dbt("test", "--vars", "{validate_live_data: true}")
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        airflow_run_id = get_current_context()["run_id"]
        LOG.error("WEATHER_DBT_ALERT airflow_run=%s ingestion_run=%s", airflow_run_id, ingestion_run_id)
        raise
    return ingestion_run_id
