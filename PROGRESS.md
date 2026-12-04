# Progress

## 2026-12-03

- Audited the five existing empty files. Git was on `main`, with no commits or tracked files.
- WSL reported 12 CPUs, 7.7 GiB RAM and 948 GiB free disk space. The previous stack uses ports 5000, 8000, 8088 and 6379.
- Found Python 3.14.7, Node.js 24.19.0, npm 11.19.0, Git 2.53.0, Docker Engine 28.5.2 and Compose 2.40.3. Created a Python venv without pip because the collector has no third-party dependencies.
- Validated the configured 20 cities and 13 metropolitan regions. Coordinates are checked for valid ranges.
- Open-Meteo returned HTTP 200 for Paris and for all 20 cities on each of two subsequent runs. The Paris smoke test inserted one sample, the first nationwide run inserted 19 and the repeat inserted zero.
- `make test PYTHON=.venv/bin/python` passed five tests. Unit tests use synthetic responses and a memory-only database.
- Git ignore checks passed for `.env`, the local database and the virtual environment.

## Pending validation

The current checkpoint covers manual collection and SQLite persistence. The Compose scaffold remains empty. PostgreSQL, the runtime dependency matrix, provider-equivalent quota enforcement and the rest of the MVP remain pending. No remote publication was performed.

## PostgreSQL checkpoint

- Built the Python 3.13 collector and initialized PostgreSQL 16.13 under Compose with an internal warehouse network, a persistent volume and distinct admin, writer and reader credentials.
- Ran two real collections for 20 cities. The first inserted 20 rows, and the second inserted zero. Both finished with zero failures.
- Verified role permissions and restored all 20 samples into a temporary database. Restarted PostgreSQL and repeated the checks successfully.
- Confirmed the five existing Python tests pass and the local environment file is ignored with filesystem mode 600.

The remaining warehouse work includes history, forecasts, air quality, ingestion run tracking, and quota enforcement.

## Forecast checkpoint

- Applied migration 002 to the existing PostgreSQL volume and collected real forecasts for 20 cities.
- Verified 20 snapshots, 3,360 UTC hourly points and 140 daily rows. An immediate repeat inserted zero points and failed for zero cities.
- Seven Python tests passed, including series alignment and solar time conversion across the Paris daylight-saving switch. The current-conditions collector still succeeded for Paris.

## Open-Meteo budget checkpoint

- Applied migration 003 to the existing warehouse. Added transactional reservations for every attempt by the PostgreSQL collector, including retries.
- Verified one current request plus two forecast requests for Paris. The database recorded three HTTP attempts and 3.20 estimated equivalent calls. A container run with a one-call minute limit stopped before sending a current-weather request.
- All ten Python tests passed, including a simulated upstream 503 followed by a denied retry.

## ERA5 history checkpoint

- Applied migration 004 and validated real Open-Meteo ERA5 data from 2026-10-28 through 2026-11-26 inclusive.
- Verified 14,400 hourly records in PostgreSQL, exactly 720 for each of the 20 cities. An immediate rerun skipped all 60 complete windows, made no archive calls and inserted zero rows.
- All 13 Python tests passed, including date validation, chunking and archive quota accounting.

## Local current-weather API

- Started the FastAPI service and the periodic PostgreSQL collector with Compose. The first automatic collection inserted 20 current samples with zero failures.
- Verified health, all 20 cities, a fresh Paris sample, HTTP 404 for an unknown city and HTTP 422 for a malformed city ID. Confirmed port 8001 also responded from Windows.
- All 13 existing Python tests passed. The first automatic cycle was observed. The ten-minute interval is configured in the collector loop.

## Forecast and history API

- Rebuilt and started the API with dedicated forecast and history routes.
- Verified 168 hourly forecast points, seven local forecast dates and 24 ERA5 points for Paris on 2026-11-26. Invalid date ranges returned 422 and an unknown forecast city returned 404.
- Confirmed current-weather API coverage for 20 cities and reran all 13 Python tests successfully.

## Air quality checkpoint

- Collected CAMS Europe hourly estimates via Open-Meteo for all 20 cities. The 72-point Paris smoke test and 1,368 remaining writes produced 1,440 hourly points. An immediate repeat wrote zero rows and reported zero failures.
- Validated the API response for every city and the 404 response for an unknown city. All 15 Python unit tests passed.
- Collection is on demand. Regional aggregations and scheduled updates are pending.

## Reconciliation with the 22-phase specification

The full French specification is preserved in docs/cahier-des-charges.md. TASKS.md now tracks each phase and its outstanding acceptance criteria. The initial local collector, API and raw warehouse represent part of the MVP. Airflow, Next.js, the interactive map and GitHub Actions remain outstanding.

- Built five dbt PostgreSQL views across staging, intermediate and analytics. All five dbt data tests passed on the local warehouse.
- The regional FastAPI endpoint returned 13 regions and 20 contributing cities for 2026-11-25. The transformation averages the daily means of cities with complete hourly temperature coverage.
- The existing API checks for current conditions, forecasts, history and air quality passed. All 15 Python unit tests passed.

## Sprint supervision

The independent supervisor accepted S0.1 after rerunning the Python tests (15 passed), dbt data tests (5 passed) and live API checks (health OK, 20 distinct cities, 13 regions and 20 contributing cities for 2026-11-25). Verified that the tracker rejects a skipped task and a submission approved under the author's identity. S1.1 is open. See [the decision log](docs/revues-sprints.json).

## S1.1 — PostgreSQL ingestion journal

Accepted after independent replay of nine integration scenarios in a disposable database. Validated timestamps, row counts, duplicates, partial failures, quota stops, air-quality revisions, forecast points and partially completed historical windows. All 15 unit tests passed and the live API smoke checks passed. The first scheduled run after deployment reported 20 validated current samples, 20 unchanged and zero errors. Forced process termination and orphan reconciliation were not exercised in this review.

## S1.2 — 2026-12-04

Accepted by reviewer revue_s12. In a fresh Python 3.13 environment, Ruff passed, mypy reported no issues in 11 source files and Pytest passed all 15 tests. The reviewer independently reran the disposable PostgreSQL integration checks. A temporary registry supplied through --config added Angers; both the location metadata and the associated synthetic sample were verified in the database.

## S1.3 · Collector contract

Documented variables, units, time resolution and provenance in docs/collectors.md. The shared transport logs failed attempts with city and source. Hourly parsers check UTC alignment. Daily forecasts use the provider offset for date labels and Unix timestamps for sunrise and sunset.

Ruff and mypy passed and Pytest passed all 23 tests. Disposable PostgreSQL checks confirmed that all four collectors preserve valid rows after three simulated timeouts. Live Open-Meteo collections for Paris succeeded in all four modes. The forecast wrote 175 points, air quality wrote 72 points, and the 27 November archive wrote 24 points. The existing current sample was unchanged.

Independent review accepted S1.3. The reviewer reran Ruff, mypy, 23 Pytest tests, and the disposable PostgreSQL checks for provenance and retention of valid rows after three simulated timeouts in each of the four modes.
