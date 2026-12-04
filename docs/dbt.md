# Daily temperature models

Run `bash scripts/init-env.sh` to generate the local transformation credential. On an existing warehouse, bring PostgreSQL up to date and apply migration 006 before building.

```sh
docker compose up -d --wait postgres
docker compose exec -T postgres psql -U weather_admin -d weather -f /docker-entrypoint-initdb.d/006_dbt.sql
docker compose run --rm dbt build
```

The pinned container runs dbt Core and dbt-postgres 1.9.0. The weather_dbt account can read the geographic dimension and hourly history, and owns the staging, intermediate and analytics schemas. The API reader can query analytics views.

Daily minima, means and maxima derive from ERA5 hourly temperatures grouped by local date. The city mart exposes counts and flags partial days at the archive boundaries. Regional means give each city with complete temperature coverage equal weight. The result describes monitored cities in the region. Run dbt build after schema or model changes. The views reflect new warehouse data on read.
