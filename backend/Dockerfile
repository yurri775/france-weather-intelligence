FROM python:3.13.18-slim-trixie
WORKDIR /app
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/app/ app/
ARG WEATHER_VERSION=local
LABEL org.opencontainers.image.revision=$WEATHER_VERSION \
      org.opencontainers.image.version=$WEATHER_VERSION \
      org.opencontainers.image.source="https://github.com/yurri775/france-weather-intelligence"
ENV WEATHER_VERSION=$WEATHER_VERSION
USER 65532:65532
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
