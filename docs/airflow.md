# Local Airflow 3.4

The Airflow stack has its own Compose project, metadata database and volumes. The API server, scheduler and DAG processor use the pinned Apache Airflow 3.4.0 Python 3.13 slim image with the PostgreSQL driver added. LocalExecutor runs a maximum of two tasks in parallel. The containers run as non-root users with no added Linux capabilities. The DAG directory is mounted read-only.

From WSL, start the Airflow stack and activate current-weather collection.

```sh
bash scripts/start-airflow-weather.sh
```

The startup script waits for the weather database, stops the legacy periodic collector, starts Airflow and unpauses the six weather DAGs. Only the scheduler receives warehouse writer and dbt credentials. It mounts the ingestion and dbt projects read-only. The scheduler runs dbt Core 1.9.11 and dbt-postgres 1.9.1 from a dedicated Python environment in the Airflow image. Each DAG allows one active run and skips missed Airflow intervals.

| DAG | Default schedule (UTC) | Schedule override |
| --- | --- | --- |
| `weather_current_ingestion` | Every ten minutes | `WEATHER_CURRENT_SCHEDULE` |
| `weather_forecast_ingestion` | Hourly at minute 05 | `WEATHER_FORECAST_SCHEDULE` |
| `air_quality_ingestion` | Hourly at minute 25 | `WEATHER_AIR_QUALITY_SCHEDULE` |
| `weather_history_backfill` | Daily at 02:35 | `WEATHER_HISTORY_SCHEDULE` |
| `data_quality_monitoring` | Hourly at minutes 12, 32 and 52 | `WEATHER_QUALITY_SCHEDULE` |
| `database_maintenance` | Daily at 03:45 | `WEATHER_MAINTENANCE_SCHEDULE` |

The four DAGs share the existing PostgreSQL request budget. A quota stop records the outcome and fails the current Airflow task immediately. Forecast, air-quality and history tasks retry other failures once after five minutes. Run the startup script again after changing a schedule.

Open [Airflow](http://127.0.0.1:8082) and sign in as `admin`. Retrieve the generated local password in your own terminal.

```sh
docker compose --env-file .env.airflow -f airflow.compose.yml \
  exec -T airflow-api cat /opt/airflow/logs/local-passwords.json
```

Keep `.env.airflow` with the local metadata volume. The initializer preserves existing credentials. If port 8082 is occupied, set `AIRFLOW_UI_PORT` when starting the stack. PostgreSQL uses only the internal metadata network. The metadata database restarts with Docker unless it was explicitly stopped. If Airflow was stopped, run the startup command again to reuse its existing volumes.

Run `bash scripts/check-airflow.sh` to verify startup, migration, health, authentication and container permissions on disposable volumes. To stop the local stack and preserve its metadata, use the Compose command below.

```sh
docker compose --env-file .env --env-file .env.airflow \
  -f airflow.compose.yml -f airflow.weather.compose.yml stop
```

## Weather collection, transformation and validation

The `weather_current_ingestion` DAG has three sequential tasks. `collect_current` writes current observations, `build_weather_models` applies dbt view definitions, and `validate_weather_models` checks source freshness and runs the dbt data tests, including per-city freshness. All three tasks pass the same warehouse ingestion UUID. Only one run of this DAG is active at a time. Forecast, air and ERA5 collectors update their raw tables on their own schedules. Their changes are visible through the views as soon as the raw transactions commit.

When validation fails, its log includes the dbt error and a `WEATHER_DBT_ALERT` event with the Airflow run ID and ingestion UUID. The Data Freshness mart lists the affected dataset, city and age. Once the source recovers, the next successful scheduled cycle validates the pipeline again. Use the Airflow trigger button on `weather_current_ingestion` to run a cycle manually.

Check the two latest completed scheduled runs with `EXPECT_DBT=1 bash scripts/check-weather-dag.sh`. This verifies task order, success and all three links to the warehouse journal. Pass an optional UTC upper bound to replay a known pair.

## Manual history and restart verification

Use the Airflow trigger form on `weather_history_backfill`. Leave dates empty to cover the seven publishable UTC days ending seven days before the run date. For a targeted backfill, set both dates and optionally choose one city. Explicit ranges are inclusive and allow up to 31 UTC days.

```json
{"city":"paris","start":"2026-10-27","end":"2026-10-27"}
```

A repeat skips completed history windows without reserving quota for them. The archive collector validates dates again at execution. Each successful task returns the warehouse run ID through XCom.

`bash scripts/check-additional-weather-dags.sh PREFIX CITY YYYY-MM-DD` verifies four previously recorded manual runs and their PostgreSQL journal rows. The expected run ID suffixes are `-forecast`, `-air`, `-history` and `-resume`. Add `--trigger` only when testing with a city/date that has no ERA5 rows. That mode performs real collection, including a repeat of the same archival date.

## Quality alerts and retention

`data_quality_monitoring` checks the latest sample for every active city and looks for duplicate current-weather rows. It reports missing, future-dated and stale samples. The default age threshold is 45 minutes. Override it with `WEATHER_CURRENT_MAX_AGE_MINUTES`. A failed check retries once after 30 seconds. After the second failure, `alert_quality_failure` writes `WEATHER_QUALITY_ALERT` to its Airflow task log and preserves the failed DAG status. Open the `check_current_quality` task log in the same run to see the affected cities. A successful check skips the alert task.

`database_maintenance` reports how many ERA5 rows exceed `WEATHER_HISTORY_RETENTION_DAYS`, which defaults to 90 days. The report includes the UTC cutoff and is available in the task log and return value. Both DAGs connect as the warehouse reader in a read-only transaction. Use the separate [explicit retention command](postgresql.md#history-retention-and-budget-recovery) for deletion.

Set either operations schedule to `manual` to use only manual runs. `bash scripts/check-airflow-operations.sh` creates a disposable warehouse and separate Airflow project, tests stale data, the bounded retry and alert, inserts a fresh sample and verifies success and the read-only retention preview.

## Verify the current-weather DAG

The `collect_current` task stores its PostgreSQL ingestion UUID as its Airflow return value (XCom). The task logs include the same UUID. Query `raw.ingestion_runs` with that UUID to see the city counts and writes.

Run `bash scripts/check-weather-dag.sh` after two scheduled runs have completed. The check links both runs to their PostgreSQL journal rows and verifies that the legacy scheduler is stopped and the warehouse has no duplicate samples. Supply an optional UTC upper bound to replay the checks for an earlier pair. The verifier uses the metadata schema of the pinned Airflow version.

During initial validation, I used `WEATHER_CURRENT_SCHEDULE='* * * * *'` for a short live test. The standard schedule was then restored by rerunning the start script without an override. See the [sprint criteria](sprints.md).
