FROM python:3.13.18-slim-trixie
WORKDIR /project
RUN pip install --no-cache-dir 'dbt-core==1.9.11' 'dbt-postgres==1.9.1'
ARG WEATHER_VERSION=local
LABEL org.opencontainers.image.revision=$WEATHER_VERSION \
      org.opencontainers.image.version=$WEATHER_VERSION \
      org.opencontainers.image.source="https://github.com/yurri775/france-weather-intelligence"
USER 65532:65532
ENTRYPOINT ["dbt"]
