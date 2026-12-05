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
| `/v1/weather/current` | Latest modeled conditions for each active city |
| `/v1/weather/current/paris` | Latest modeled conditions for Paris |

Each response reports validity and retrieval timestamps, source, source
interval in seconds and a freshness status. A sample is stale after 30 minutes
from validity. A configured city with no stored sample is unavailable. Unknown
cities return 404, malformed IDs return 422 and database failures return 503.

Airflow schedules the collector every ten minutes.
It uses the shared Open-Meteo request budget. API requests read persisted
samples. Open-Meteo data represents modeled current conditions with a typical
15-minute interval. See the [provider documentation](https://open-meteo.com/en/docs).

Run `python3 scripts/check-api.py` from WSL to check the live service.

## Forecasts and history

- `GET /v1/weather/forecast/paris` returns the latest stored forecast with 168 UTC hourly points and seven local calendar days. It includes the source and retrieval timestamp. Refresh the forecast with `docker compose run --rm collector --forecast`.
- `GET /v1/weather/history/paris?start=2026-11-26&end=2026-11-26` returns stored ERA5 hourly values for an inclusive UTC date range. Request up to 31 complete days in the past. Compare `available_hours` with `expected_hours` to detect gaps. Use the documented history backfill to load dates before querying them.

Run `python3 scripts/check-api.py --history-date 2026-11-26` to verify the sample date, forecast and current endpoints against the local warehouse.

## Air quality

`GET /v1/weather/air-quality/paris` returns the estimate for the current UTC hour, if available, and stored hourly estimates for today and the next two UTC dates. Each point includes the European AQI category, six pollutant concentrations in micrograms per cubic metre and the collection timestamp. A missing concentration or index is returned as null.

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
