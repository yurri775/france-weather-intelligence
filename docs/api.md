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
| `/api/v1/cities` | Paged active city registry |
| `/api/v1/cities/{city_id}` | Active city coordinates, region and time zone |
| `/api/v1/weather/current` | Paged latest modeled conditions |
| `/api/v1/weather/current/{city_id}` | Most recent modeled conditions for a city |
| `/api/v1/weather/history/{city_id}` | ERA5 history and coverage for an inclusive UTC date range |
| `/api/v1/weather/forecast/{city_id}` | Latest stored hourly and daily forecast |
| `/api/v1/air-quality` | Paged city estimates for the current UTC hour |
| `/api/v1/air-quality/{city_id}` | A city's current estimate and three days of hourly CAMS values |

The three list routes return `items`, `total`, `limit` and `offset` in stable city ID order. `total` counts all cities matching the filters. Use `limit` from 1 to 100 (default 20), `offset` from 0 to 10,000 (default 0), `region` for an exact case-insensitive region name and `q` for a literal case-insensitive substring in the city name or ID. A page beyond the results has an empty list and keeps the total.

```sh
curl -G http://127.0.0.1:8001/api/v1/cities --data-urlencode 'region=Île-de-France'
curl 'http://127.0.0.1:8001/api/v1/weather/current?limit=5&offset=0'
curl 'http://127.0.0.1:8001/api/v1/air-quality?q=lille'
```

The `/v1/weather/...` compatibility routes retain their response shapes, including the array returned by `/v1/weather/current`.

`/ready` returns `{"status":"ready"}` once the reader role can access the required relations. It returns 503 when PostgreSQL or a required relation is unavailable. The probe checks the schema and permissions and works with empty tables. Apply the [dbt setup](dbt.md) before checking readiness.

Current weather reports validity and retrieval timestamps, source, interval in seconds and freshness. A sample is stale after 30 minutes from validity. A configured city with no stored sample is unavailable and has null weather fields. The canonical routes include units by measurement name. Unknown or inactive cities return 404, malformed IDs or filters return 422 and database failures return 503.

Airflow schedules the collector every ten minutes.
It uses the shared Open-Meteo request budget. API requests read persisted
samples. Open-Meteo data represents modeled current conditions with a typical
15-minute interval. See the [provider documentation](https://open-meteo.com/en/docs).

Run `python3 scripts/check-api-v1.py` to verify the canonical OpenAPI paths, pagination, filters and legacy compatibility on the populated local warehouse. Run `bash scripts/check-api-fixtures.sh` to verify absent data and unavailability on a disposable database. `python3 scripts/check-api.py --history-date 2026-10-27 --air-quality` verifies the original readings routes.

## Forecasts and history

- `GET /v1/weather/forecast/paris` returns the latest stored forecast with 168 UTC hourly points and seven local calendar days. It includes the source and retrieval timestamp. Refresh the forecast with `docker compose run --rm collector --forecast`.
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

## Regional temperature statistics

`GET /api/v1/analytics/regional?day=2026-11-25` reads the regional dbt mart. Each city's complete daily mean has equal weight. The response includes the number of contributing cities and their temperature range. A date with no eligible city returns an empty list. See [dbt setup](dbt.md).
