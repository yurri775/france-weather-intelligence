FROM python:3.13.18-slim-bookworm
WORKDIR /app
RUN pip install --no-cache-dir 'psycopg==3.3.9' 'psycopg-binary==3.3.9'
COPY ingestion/config/ ingestion/config/
COPY ingestion/weather/ ingestion/weather/
USER 65532:65532
ENTRYPOINT ["python", "-m", "ingestion.weather.postgres"]
