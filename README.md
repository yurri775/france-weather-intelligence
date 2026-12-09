# France Weather Intelligence

Local weather data platform for 20 cities across 13 metropolitan French regions. It connects Open-Meteo collectors, PostgreSQL, dbt, Airflow, FastAPI and a Next.js dashboard.

## First installation in WSL

Install Docker with Compose v2, OpenSSL, Python 3.11 or later and Node.js 20.9 or later. Run from the repository root. The initialization script creates the local database credentials.

```sh
bash scripts/init-env.sh
docker compose up -d --wait postgres
docker compose run --build --rm collector --history
docker compose run --rm collector --forecast
docker compose run --rm collector --air-quality
docker compose run --rm collector
docker compose run -T --rm dbt build
bash scripts/start-airflow-weather.sh
docker compose --profile live up -d --build --wait api
python3 scripts/init-dashboard-airflow.py
npm --prefix frontend ci
npm --prefix frontend run dev
```

Open the [dashboard](http://127.0.0.1:3000), the [FastAPI documentation](http://127.0.0.1:8001/docs) or [Airflow](http://127.0.0.1:8082). The API and Airflow listen on localhost. PostgreSQL uses a private Docker network. The first historical import loads 30 complete UTC days ending seven days before the current date. These initial collections use the Open-Meteo public API and require network access.

For later starts, run the Airflow startup script, the API Compose command and the frontend dev command. The existing PostgreSQL volume keeps previously collected data.

## Installation and recovery check

Run `python3 scripts/check-installation.py` from WSL. It uses fresh Docker projects, volumes and automatically allocated localhost ports. It runs the installation with real Open-Meteo data, checks the services and verifies a PostgreSQL restart and a side-by-side restoration. The temporary projects and archive are removed after the check. See [PostgreSQL backup and restore](docs/postgresql.md#backup-and-restore).

## Legacy SQLite collector

The standalone collector requires Python 3.11 or later with SQLite and system timezone data. Run from the repository root in WSL.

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

## End-to-end checks

`make coverage` runs the Python unit tests and reports statement and branch coverage for `ingestion/weather`. With the warehouse running and Chromium installed as described in the frontend guide, run the isolated outage scenario from WSL.

```sh
python3 scripts/check-weather-outage.py
```

The check uses a temporary PostgreSQL database and a separate FastAPI instance. A mocked provider response creates a Paris reading. The scenario advances its age by an hour, then injects three transport timeouts. Desktop and mobile Chromium verify the initial freshness and the later warning, both on the overview and on the city page. The collector test compares the stored observation before and after the failures. The test also reports FastAPI coverage for the requests exercised during the scenario.

## API and dashboard verification

See [the API guide](docs/api.md) for reading samples and analytics. The [frontend guide](frontend/README.md) includes the production build and browser verification.

The [original specification](docs/cahier-des-charges.md) and [phase tracker](TASKS.md) describe the full project. Run the [dbt setup](docs/dbt.md) to enable regional temperature analytics.

Track the active sprint task with `python3 scripts/sprint.py status` in WSL. Each task has an acceptance check and an independent reviewer. See the [sprint plan](docs/sprints.md).
