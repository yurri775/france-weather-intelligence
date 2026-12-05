"""Serve the France Weather Intelligence read API."""

from typing import Any

import psycopg
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

from . import repository
from .api import analytics, cities, operations, weather
from .schemas.weather import ApiError, ServiceStatus

app = FastAPI(title="France Weather Intelligence", version="0.3.0")
WAREHOUSE_ERROR: dict[int | str, dict[str, Any]] = {503: {"model": ApiError, "description": "Warehouse unavailable"}}
app.include_router(cities.router)
app.include_router(weather.router)
app.include_router(analytics.router)
app.include_router(operations.router)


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