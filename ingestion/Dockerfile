FROM python:3.13.18-slim-trixie
WORKDIR /app
RUN pip install --no-cache-dir 'psycopg==3.3.9' 'psycopg-binary==3.3.9'
COPY ingestion/config/ ingestion/config/
COPY ingestion/weather/ ingestion/weather/
ARG WEATHER_VERSION=local
LABEL org.opencontainers.image.revision=$WEATHER_VERSION \
      org.opencontainers.image.version=$WEATHER_VERSION \
      org.opencontainers.image.source="https://github.com/yurri775/france-weather-intelligence"
USER 65532:65532
ENTRYPOINT ["python", "-m", "ingestion.weather.postgres"]
