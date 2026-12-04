# Initial architecture

The current flow is Open-Meteo Forecast API → Python collector → local SQLite.
SQLite is a temporary validation store for testing collection and deduplication before the PostgreSQL migration. The collector uses the standard library and HTTPS connection reuse. Each city is committed independently so a temporary upstream failure does not invalidate previously persisted samples.

## Target

Open-Meteo → Python ingestion → PostgreSQL raw schema → dbt staging, intermediate and analytics → FastAPI → Next.js. Airflow schedules ingest and transformations. Validate the integration before enabling optional AI or monitoring services.

The current run is sequential and attempts each request up to three times. For the 20 configured cities a full run issues at most 60 HTTP requests. This counts HTTP attempts only. Provider-equivalent weights, persistent shared quotas and scheduling are pending. Keep the collector manually triggered until they are verified.

Use PostgreSQL transactions, separate write and read roles, and distinct tables for current data, historical data and forecasts. Store timestamps in UTC and use local timezone only for presentation and calendar aggregations.

## PostgreSQL checkpoint

The Compose collector writes to a private PostgreSQL instance using the same Open-Meteo client as the SQLite command. The first migration separates the location dimension and current samples. Each successful sample is committed independently and the primary key prevents duplicate inserts. See [PostgreSQL operations](postgresql.md).
