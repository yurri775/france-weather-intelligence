"""Monitor current data and preview archive retention in Airflow."""

import json
import logging
import os
from datetime import UTC, datetime, timedelta

from airflow.sdk import dag, get_current_context, task
from airflow.sdk.exceptions import AirflowFailException

LOG = logging.getLogger(__name__)
DAG_OPTIONS = {
    "start_date": datetime(2026, 12, 1, tzinfo=UTC),
    "catchup": False,
    "max_active_runs": 1,
    "is_paused_upon_creation": True,
    "tags": ["weather", "operations"],
}


def schedule(variable, default):
    value = os.environ.get(variable, default)
    return None if value == "manual" else value


def positive_setting(variable, default):
    raw = os.environ.get(variable, str(default))
    try:
        value = int(raw)
    except ValueError as exc:
        raise AirflowFailException(f"{variable} must be a positive integer") from exc
    if value <= 0:
        raise AirflowFailException(f"{variable} must be a positive integer")
    return value


@dag(
    dag_id="data_quality_monitoring",
    schedule=schedule("WEATHER_QUALITY_SCHEDULE", "12,32,52 * * * *"),
    **DAG_OPTIONS,
)
def data_quality_monitoring():
    @task(execution_timeout=timedelta(minutes=1), retries=1, retry_delay=timedelta(seconds=30))
    def check_current_quality() -> dict:
        from ingestion.weather.operations import current_quality, reader_connection

        max_age = positive_setting("WEATHER_CURRENT_MAX_AGE_MINUTES", 45)
        with reader_connection() as database:
            report = current_quality(database, max_age)
        LOG.info("Current weather quality: %s", json.dumps(report, sort_keys=True))
        if not report["active_cities"] or any(
            report[key] for key in ("missing", "stale", "future", "duplicate_samples")
        ):
            raise RuntimeError("Weather quality check failed: " + json.dumps(report, sort_keys=True))
        return report

    @task(trigger_rule="one_failed", retries=0)
    def alert_quality_failure():
        run_id = get_current_context()["run_id"]
        message = f"WEATHER_QUALITY_ALERT run_id={run_id}. See check_current_quality task logs."
        LOG.error(message)
        # Keep the run failed when the downstream alert completes.
        raise AirflowFailException(message)

    check_current_quality() >> alert_quality_failure()


@dag(
    dag_id="database_maintenance",
    schedule=schedule("WEATHER_MAINTENANCE_SCHEDULE", "45 3 * * *"),
    **DAG_OPTIONS,
)
def database_maintenance():
    @task(execution_timeout=timedelta(minutes=2), retries=1, retry_delay=timedelta(minutes=2))
    def preview_history_retention() -> dict:
        from ingestion.weather.operations import history_retention_preview, reader_connection

        days = positive_setting("WEATHER_HISTORY_RETENTION_DAYS", 90)
        with reader_connection() as database:
            report = history_retention_preview(database, days)
        LOG.info("History retention preview: %s", json.dumps(report, sort_keys=True))
        return report

    preview_history_retention()


quality_dag = data_quality_monitoring()
maintenance_dag = database_maintenance()
