# Local weather API

From the repository root in WSL, initialize the local environment if needed with
`bash scripts/init-env.sh`, apply any pending warehouse migrations described in
[PostgreSQL operations](postgresql.md), then start both services.

```sh
docker compose --profile live up -d --build --wait api
bash scripts/start-airflow-weather.sh
```

Open [Swagger](http://127.0.0.1:8001/docs) in a browser. The service publishes
port 8001 on loopback and uses the PostgreSQL reader account.

| Path | Result |
| --- | --- |
| `/health` | Warehouse connectivity |
| `/ready` | Read access to the warehouse relations used by the API, including the regional dbt view |
| `/version` | Deployed revision: `{"version":"<sha>","service":"api"}` |
| `/api/v1/cities` | Paged active city registry |
| `/api/v1/cities/{city_id}` | Active city coordinates, region and time zone |
| `/api/v1/weather/current` | Paged latest modeled conditions |
| `/api/v1/weather/current/{city_id}` | Most recent modeled conditions for a city |
| `/api/v1/weather/history/{city_id}` | ERA5 history and coverage for an inclusive UTC date range |
| `/api/v1/weather/forecast/{city_id}` | Latest stored hourly and daily forecast |
| `/api/v1/air-quality` | Paged city estimates for the current UTC hour |
| `/api/v1/air-quality/{city_id}` | A city's current estimate and three days of hourly CAMS values |
| `/api/v1/weather/compare` | Current temperatures and optional daily ERA5 history for selected cities |
| `/api/v1/analytics/availability` | Most recent local calendar date with ERA5 aggregates, or `latest_day: null` for an empty archive |
| `/api/v1/analytics/national` | Temperature aggregates across covered cities |
| `/api/v1/analytics/regional` | Temperature aggregates by region |
| `/api/v1/analytics/extremes` | Cities tied for the lowest and highest temperatures |
| `/api/v1/pipeline/status` | Latest attempt and last successful run for each data collector. An attempt whose owning connection has disappeared is reported as interrupted. |
| `/api/v1/data/freshness` | Freshness by active city and dataset |

The three list routes return `items`, `total`, `limit` and `offset` in stable city ID order. `total` counts all cities matching the filters. Use `limit` from 1 to 100 (default 20), `offset` from 0 to 10,000 (default 0), `region` for an exact case-insensitive region name and `q` for a literal case-insensitive substring in the city name or ID. A page beyond the results has an empty list and keeps the total.

```sh
curl -G http://127.0.0.1:8001/api/v1/cities --data-urlencode 'region=Île-de-France'
curl 'http://127.0.0.1:8001/api/v1/weather/current?limit=5&offset=0'
curl 'http://127.0.0.1:8001/api/v1/air-quality?q=lille'
```

The `/v1/weather/...` compatibility routes retain their response shapes, including the array returned by `/v1/weather/current`.

Every API response carries the `X-Weather-Version` header and the dashboard footer displays the same revision (`data-testid="deployed-version"`). `WEATHER_VERSION` is injected at image build time as an OCI `org.opencontainers.image.revision` label and at runtime into the API and Next.js services. `python3 scripts/deploy.py deploy --ref <sha>` builds commit-tagged images and verifies `/version`, the header, the rendered page version and an optional city reading.

```sh
curl -fsS http://127.0.0.1:8001/version
curl -fsSI http://127.0.0.1:8001/version | grep -i x-weather-version
```

`/ready` returns `{"status":"ready"}` once the reader role can access the required relations. It returns 503 when PostgreSQL or a required relation is unavailable. The probe checks the schema and permissions and works with empty tables. Apply the [dbt setup](dbt.md) before checking readiness.

Current weather reports validity and retrieval timestamps, source, interval in seconds and freshness. A sample is stale after 30 minutes from validity. Observations with a validity time in the future are skipped when serving current conditions. A configured city with no eligible sample is unavailable and has null weather fields. The canonical routes include units by measurement name. Unknown or inactive cities return 404, malformed IDs or filters return 422 and database failures return 503.

Airflow schedules the collector every ten minutes.
It uses the shared Open-Meteo request budget. API requests read persisted
samples. Open-Meteo data represents modeled current conditions with a typical
15-minute interval. See the [provider documentation](https://open-meteo.com/en/docs).

Run `python3 scripts/check-api-v1.py` to verify the canonical OpenAPI paths, pagination, filters and legacy compatibility on the populated local warehouse. Run `bash scripts/check-api-fixtures.sh` to verify absent data and unavailability on a disposable database. `python3 scripts/check-api.py --history-date 2026-10-27 --air-quality` verifies the original readings routes.

## Forecasts and history

- `GET /v1/weather/forecast/paris` returns the latest stored forecast with 168 UTC hourly points starting at the hour of collection and seven local calendar days. It includes the source and retrieval timestamp. Refresh the forecast with `docker compose run --rm collector --forecast`.
- `GET /v1/weather/history/paris?start=2026-11-26&end=2026-11-26` returns stored ERA5 hourly values for an inclusive UTC date range. Request up to 31 complete days in the past. Compare `available_hours` with `expected_hours` to detect gaps. Use the documented history backfill to load dates before querying them.

The canonical history response adds `coverage` with `complete`, `partial` or `unavailable`. The canonical forecast response adds separate hourly and daily units and reports a stored forecast as stale after 12 hours from retrieval. Sunrise and sunset values are ISO 8601 timestamps in UTC.

## Air quality

`GET /v1/weather/air-quality/paris` returns the estimate for the current UTC hour, if available, and stored hourly estimates for today and the next two UTC dates. Each point includes the European AQI category, six pollutant concentrations in micrograms per cubic metre and the collection timestamp. A missing concentration or index is returned as null.

The canonical air-quality responses include the units and a freshness status based on the retrieval time of the current UTC-hour estimate. That estimate is unavailable when its timestamp is absent and stale when it was retrieved more than 36 hours ago.

Data comes from [CAMS European air quality forecasts](https://ads.atmosphere.copernicus.eu/datasets/cams-europe-air-quality-forecasts) via the [Open-Meteo Air Quality API](https://open-meteo.com/en/docs/air-quality-api). CAMS is the Copernicus Atmosphere Monitoring Service.

On a warehouse created before this feature, start PostgreSQL and apply migration 005 before rebuilding. Airflow refreshes air quality hourly. The same collector is available for on-demand updates.

```sh
docker compose up -d --wait postgres
docker compose exec -T postgres psql -U weather_admin -d weather \
  -f /docker-entrypoint-initdb.d/005_air_quality.sql
docker compose run --build --rm collector --air-quality
docker compose --profile live up -d --build --wait api
python3 scripts/check-api.py --air-quality
```

## City comparison and historical temperature statistics

Repeat `city_id` for two to ten distinct active cities in the comparison. The response follows the requested city order. Each city includes its latest modeled temperature with source, validity and freshness. Set `day` or both `start` and `end` to include ERA5 daily temperatures, coverage, departures from regional means and anomalies. The current snapshot is null for a city awaiting measurements. Historical dates without rows are omitted.

The national, regional and extremes routes require `day` or an inclusive `start` and `end` range of up to 31 local calendar days. Temperatures ending in `_c` are in degrees Celsius. The historical aggregates include days with full hourly ERA5 temperature coverage. Each covered city contributes equally to the national mean. Regional results can be filtered by exact region name, ignoring case. Regions or dates without eligible cities return an empty list.

Extremes default to national scope. Set `scope=regional` for all regions, or supply `region` for a single region. Filter either scope with `extreme=coldest` or `extreme=hottest`. Each tied city has its own row. [dbt models](dbt.md)

```sh
curl 'http://127.0.0.1:8001/api/v1/weather/compare?city_id=lille&city_id=marseille&day=2026-11-25'
curl 'http://127.0.0.1:8001/api/v1/analytics/national?start=2026-11-25&end=2026-11-27'
curl 'http://127.0.0.1:8001/api/v1/analytics/extremes?day=2026-11-25&scope=regional'
```

## Pipeline status and freshness

The pipeline status response contains one row per collector, with the latest attempt, its duration, record counts and the last success. The summary is degraded when a collector is partial, failed, interrupted, quota-limited or has never run. A running collector keeps the summary healthy when it has a previous success and the other collectors are healthy.

The freshness route supports `city_id`, `dataset` and `status` filters. It returns items ordered by city ID and dataset with `limit` (1 to 100, default 100) and `offset` (0 to 10,000). The counts for fresh, stale, future and missing cover all filtered rows before pagination. A missing timestamp has a null age. Age and the configured maximum are both in minutes. [Freshness definitions](dbt.md)

Run `python3 scripts/check-api-v1.py --scenario analytics` to compare the HTTP responses with the deployed marts. `bash scripts/check-api-fixtures.sh` exercises the degraded states and 503 behavior in an isolated warehouse.
