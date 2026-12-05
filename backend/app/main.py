"""Serve the France Weather Intelligence read API."""

from datetime import date
from typing import Annotated, Any

import psycopg
from fastapi import FastAPI, Query, Request, Response
from fastapi.responses import JSONResponse

from . import repository
from .api import cities, weather
from .schemas.weather import ApiError, RegionalWeather, ServiceStatus

app = FastAPI(title="France Weather Intelligence", version="0.2.0")
WAREHOUSE_ERROR: dict[int | str, dict[str, Any]] = {503: {"model": ApiError, "description": "Warehouse unavailable"}}
app.include_router(cities.router)
app.include_router(weather.router)


@app.exception_handler(psycopg.Error)
async def warehouse_error(request: Request, error: psycopg.Error):
    return JSONResponse(status_code=503, content={"detail": "Warehouse unavailable"})


@app.get("/health", response_model=ServiceStatus, tags=["Operations"], responses=WAREHOUSE_ERROR)
def health():
    repository.check_health()
    return {"status": "ok"}


@app.get("/ready", response_model=ServiceStatus, tags=["Operations"], responses=WAREHOUSE_ERROR)
def ready(response: Response):
    response.headers["Cache-Control"] = "no-store"
    repository.check_readiness()
    return {"status": "ready"}


@app.get("/api/v1/analytics/regional", response_model=list[RegionalWeather], tags=["Analytics"])
def regional_weather(day: Annotated[date, Query(description="Local calendar date")]):
    return repository.regional_weather(day)
