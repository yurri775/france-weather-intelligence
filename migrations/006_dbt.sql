\set ON_ERROR_STOP on
\getenv dbt_password WEATHER_DBT_PASSWORD
BEGIN;
SELECT 'CREATE ROLE weather_dbt LOGIN' WHERE NOT EXISTS (
    SELECT 1 FROM pg_roles WHERE rolname = 'weather_dbt'
) \gexec
ALTER ROLE weather_dbt PASSWORD :'dbt_password';
GRANT CONNECT ON DATABASE weather TO weather_dbt;
GRANT USAGE ON SCHEMA raw TO weather_dbt;
GRANT SELECT ON raw.dim_location, raw.weather_history TO weather_dbt;
CREATE SCHEMA IF NOT EXISTS staging AUTHORIZATION weather_dbt;
CREATE SCHEMA IF NOT EXISTS intermediate AUTHORIZATION weather_dbt;
CREATE SCHEMA IF NOT EXISTS analytics AUTHORIZATION weather_dbt;
GRANT USAGE ON SCHEMA analytics TO weather_reader;
ALTER DEFAULT PRIVILEGES FOR ROLE weather_dbt IN SCHEMA analytics
    GRANT SELECT ON TABLES TO weather_reader;
COMMIT;
