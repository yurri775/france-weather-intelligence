# Weather transformation models

Run `bash scripts/init-env.sh` to generate the local transformation credential. On an existing warehouse, bring PostgreSQL up to date and apply migrations 006, 008, 009 and 011 before building. Fresh volumes apply them during initialization.

```sh
docker compose up -d --wait postgres
docker compose exec -T postgres psql -X -v ON_ERROR_STOP=1 -U weather_admin -d weather -f /docker-entrypoint-initdb.d/006_dbt.sql
docker compose exec -T postgres psql -X -v ON_ERROR_STOP=1 -U weather_admin -d weather \
  -f /docker-entrypoint-initdb.d/008_dbt_sources.sql -f /docker-entrypoint-initdb.d/009_dbt_operations.sql \
  -f /docker-entrypoint-initdb.d/011_ingestion_run_activity.sql
docker compose run -T --rm --no-deps dbt build
```

Compose builds the dbt container with dbt Core 1.9.11 and dbt-postgres 1.9.1. The `weather_dbt` role reads the geographic and observation tables and owns the staging, intermediate and analytics schemas. The API reader can query analytics views.

Staging models expose locations, current conditions, ERA5 history, forecast snapshots and CAMS air quality. Typed column names show the measurement units, including °C, km/h, mm and µg/m³. SQL nulls represent missing measurements. Measured zeroes remain zeroes. The YAML schema and data tests describe and enforce the grain of each model.

The hourly history model uses ERA5 and keeps timestamps in UTC. Daily aggregates group those observations by the location time zone. They track expected hour slots, available slots, missing slots and non-null temperatures. The expected count derives from the UTC distance between local midnights and handles the 23-hour and 25-hour days in France. Regional means give each city with complete temperature coverage equal weight.

The anomaly model compares a complete day's mean against complete days in the previous 30 calendar days. With at least seven baseline days available, an absolute temperature deviation of 5 °C or more is flagged.

The latest forecast model uses the greatest snapshot ID per location and source, using the same ordering as the API. Its hourly and daily rows come from the same snapshot. The hourly European air-quality model keeps the original CAMS values.

The analytics schema exposes these weather and air-quality marts.

| Mart | Grain and use |
| --- | --- |
| `mart_current_weather` | One row per active city. Selects the most recent validity instant, then the latest collection time and source to break ties. Cities awaiting their first sample have null weather fields. |
| `mart_daily_weather` | One row per city and local date with ERA5 temperature statistics and coverage. |
| `mart_city_comparison` | One row per city and local date with regional mean and departure, plus the 30-day anomaly fields. Regional departure requires a complete city temperature series. |
| `mart_weather_forecast` | Hourly and daily points from the same latest snapshot per city and source. Filter `forecast_date` for the forecast's local calendar date at either resolution. |
| `mart_air_quality` | One row per city, CAMS Europe source and validity hour. Retains pollutant values in µg/m³ and assigns the European AQI bands published by [Open-Meteo](https://open-meteo.com/en/docs/air-quality-api#european-air-quality-index). Missing indices produce null categories. |
| `mart_regional_weather` | One row per region and local date. Each city with complete temperature coverage contributes equally to the mean. |
| `mart_weather_extremes` | One row per local date, national or regional scope, extreme (coldest or hottest) and tied city. Extremes use the minimum and maximum hourly temperatures of complete ERA5 days. |

On the populated local warehouse, run the following check. It compares all seven marts with queries over raw data, including city, region, comparison and extreme temperatures from 25 to 27 November 2026. It also checks read access for the API role.

```sh
docker compose exec -T postgres psql -X -U weather_admin -d weather < scripts/check-dbt-marts.sql
```

## Pipeline health and freshness

`mart_pipeline_health` lists the latest attempt, its duration, counts and status, and the last successful completion for each collector. `mart_data_freshness` gives one row per active city and dataset. It uses the validity time for current weather and ERA5, and the collection time for forecast and CAMS snapshots. The default age limits are 45 minutes for current weather, 12 hours for weather forecasts, 36 hours for CAMS, and nine days for ERA5. An identical forecast can retain its original timestamp. A repeated CAMS reading refreshes its retrieval timestamp without counting as a revision. The CAMS freshness mart uses the currently valid hour and requires at least one usable value. The limits allow for forecast models with six-hour cycles and the daily CAMS Europe update. The ERA5 limit allows for the archive publication margin and daily collection. To change the current-weather limit, set `WEATHER_CURRENT_MAX_AGE_MINUTES` and rebuild. [Weather model updates](https://open-meteo.com/en/docs#data-sources) · [CAMS update frequency](https://open-meteo.com/en/docs/air-quality-api#data-sources)

The Airflow validation task checks the newest data in the four sources, then checks each active city separately. Missing, stale or future timestamps in the freshness mart fail the operational test. Run the same checks from WSL.

```sh
docker compose run -T --rm --no-deps dbt source freshness
docker compose run -T --rm --no-deps dbt test --vars '{validate_live_data: true}'
```

The views reflect new warehouse data on read. The dbt materialization uses PostgreSQL's `CREATE OR REPLACE VIEW` to keep dependent views and grants in place during builds. A change to an existing column's name or type requires a schema migration. [PostgreSQL view reference](https://www.postgresql.org/docs/16/sql-createview.html)

Run `bash scripts/check-dbt-staging.sh` to build the models in a disposable database and check daylight saving time, missing data, anomalies, coherent forecast selection, ties, AQI boundaries, pipeline status and detection of a stale source. Run `python3 scripts/check-dbt-availability.py` with the local API running to test the regional route during a build.

Generate a standalone copy of the dbt documentation and open the resulting HTML file.

```sh
mkdir -p data
docker compose run -T --rm --no-deps --entrypoint sh dbt \
  -c 'dbt docs generate --static >&2 && cat /tmp/target/static_index.html' > data/dbt-docs.html
```
