"""Schedule the four Open-Meteo collectors and link their PostgreSQL journals."""

import logging
import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from airflow.sdk import Param, dag, get_current_context, task
from airflow.sdk.exceptions import AirflowFailException

from weather_transform import build_weather_models, validate_weather_models

LOG = logging.getLogger(__name__)
DAG_OPTIONS = {
    "start_date": datetime(2026, 12, 1, tzinfo=UTC),
    "catchup": False,
    "max_active_runs": 1,
    "is_paused_upon_creation": True,
    "tags": ["weather"],
}
RETRY_DELAY = timedelta(minutes=5)


def run_ingestion(args: list[str]) -> str:
    from ingestion.weather.postgres import main

    ingestion_run_id = uuid4()
    LOG.info("Weather ingestion run_id=%s", ingestion_run_id)
    code = main(args, run_id=ingestion_run_id)
    if code == 3:
        raise AirflowFailException(f"Weather ingestion {ingestion_run_id} reached the shared quota")
    if code:
        raise RuntimeError(f"Weather ingestion {ingestion_run_id} exited with code {code}")
    return str(ingestion_run_id)


def collection_dag(dag_id, schedule, args, task_id, timeout, retries):
    @dag(dag_id=dag_id, schedule=schedule, **DAG_OPTIONS)
    def collection():
        task(
            task_id=task_id,
            execution_timeout=timedelta(minutes=timeout),
            retries=retries,
            retry_delay=RETRY_DELAY,
        )(run_ingestion)(args)

    return collection()


@dag(
    dag_id="weather_current_ingestion",
    schedule=os.environ.get("WEATHER_CURRENT_SCHEDULE", "*/10 * * * *"),
    **DAG_OPTIONS,
)
def current_collection():
    collected = task(task_id="collect_current", execution_timeout=timedelta(minutes=8))(
        run_ingestion
    )([])
    built = task(task_id="build_weather_models", execution_timeout=timedelta(minutes=3))(
        build_weather_models
    )(collected)
    task(task_id="validate_weather_models", execution_timeout=timedelta(minutes=3))(
        validate_weather_models
    )(built)


weather_current = current_collection()
weather_forecast = collection_dag(
    "weather_forecast_ingestion",
    os.environ.get("WEATHER_FORECAST_SCHEDULE", "5 * * * *"),
    ["--forecast"], "collect_forecast", 20, 1,
)
air_quality = collection_dag(
    "air_quality_ingestion",
    os.environ.get("WEATHER_AIR_QUALITY_SCHEDULE", "25 * * * *"),
    ["--air-quality"], "collect_air_quality", 12, 1,
)


@dag(
    dag_id="weather_history_backfill",
    schedule=os.environ.get("WEATHER_HISTORY_SCHEDULE", "35 2 * * *"),
    params={
        "start": Param(None, type=["null", "string"], format="date"),
        "end": Param(None, type=["null", "string"], format="date"),
        "city": Param(None, type=["null", "string"], pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$"),
    },
    **DAG_OPTIONS,
)
def history_collection():
    @task(execution_timeout=timedelta(minutes=30), retries=1, retry_delay=RETRY_DELAY)
    def backfill_history() -> str:
        from ingestion.weather.history import scheduled_history_dates

        context = get_current_context()
        params = context["params"]
        run_date = context["dag_run"].run_after.astimezone(UTC).date()
        try:
            start, end = scheduled_history_dates(params["start"], params["end"], run_date)
        except ValueError as exc:
            raise AirflowFailException(str(exc)) from exc

        args = ["--history", "--start", start.isoformat(), "--end", end.isoformat()]
        if params["city"]:
            args.extend(["--city", params["city"]])
        LOG.info("History range start=%s end=%s", start, end)
        return run_ingestion(args)

    backfill_history()


weather_history = history_collection()
