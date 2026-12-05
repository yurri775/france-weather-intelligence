# France Weather Intelligence

Local data engineering project for metropolitan France. The first delivery collects current model-based weather conditions for 20 cities across 13 regions.

## Run locally

Requires Python 3.11 or later with SQLite support and system timezone data. Run from the repository root in WSL.

```sh
python3 -m venv --without-pip .venv
.venv/bin/python -m ingestion.weather.current --city paris
make ingest
make test
```

Omit `--city` for all cities. Repeat it to select multiple cities. Edit `ingestion/config/cities.json` to extend coverage. The default database is `data/weather.sqlite3`. Use `--database` to set another path. A partial failure exits with status 1 and preserves successful writes. A local configuration or storage error exits with status 2.

Open-Meteo provides model estimates. Each sample retains its UTC validity and collection times, source and interval. Missing measurements are persisted as null. The sample key is city, validity time and source.

Data by [Open-Meteo](https://open-meteo.com/en/docs) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Use of the public endpoint is subject to the [Open-Meteo terms](https://open-meteo.com/en/terms).

See [architecture](docs/architecture.md), [tasks](TASKS.md) and [progress](PROGRESS.md).

## Python quality checks and city registry

Run `make quality` in WSL with Docker available. It creates a clean Python 3.13 environment in a disposable container, installs the pinned development tools, then runs Ruff, mypy and Pytest. The source mount is read-only. Package installation needs network access.

To verify a registry extension against PostgreSQL, run `bash scripts/check-run-log.sh` with the local warehouse running. The check adds Angers to a temporary copy of the JSON registry, invokes the collector with that file and checks the location and synthetic weather sample in a disposable database.

## PostgreSQL mode

Run the collector with a private PostgreSQL warehouse and separate service roles.
See [PostgreSQL setup, validation and backup](docs/postgresql.md).

## Local Airflow

See [local Airflow setup and verification](docs/airflow.md) for the separate Airflow 3.4 stack.

## Live weather API

```sh
docker compose --profile live up -d --build --wait api
bash scripts/start-airflow-weather.sh
```

Open [Swagger](http://127.0.0.1:8001/docs) or [Paris current weather](http://127.0.0.1:8001/v1/weather/current/paris). Airflow schedules current conditions every ten minutes. See [the API guide](docs/api.md).

## Local dashboard

With the weather API running, use Node.js 20.9 or later in WSL.

```sh
npm --prefix frontend ci
npm --prefix frontend run dev
```

Open [Météo Intelligence · France](http://127.0.0.1:3000). The [frontend guide](frontend/README.md) includes the production build and browser verification.

The [original specification](docs/cahier-des-charges.md) and [phase tracker](TASKS.md) describe the full project. Run the [dbt setup](docs/dbt.md) to enable regional temperature analytics.

Track the active sprint task with `python3 scripts/sprint.py status` in WSL. Each task has an acceptance check and an independent reviewer. See the [sprint plan](docs/sprints.md).
