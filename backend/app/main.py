"""Serve the France Weather Intelligence read API."""

from math import ceil
from os import environ
from time import monotonic
from typing import Any

import psycopg
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import RequestResponseEndpoint

from . import repository
from .api import analytics, cities, operations, weather
from .schemas.weather import ApiError, ServiceStatus, VersionInfo

WEATHER_VERSION = environ.get("WEATHER_VERSION", "dev")
app = FastAPI(title="France Weather Intelligence", version="0.3.0")
WAREHOUSE_ERROR: dict[int | str, dict[str, Any]] = {503: {"model": ApiError, "description": "Warehouse unavailable"}}
app.include_router(cities.router)
app.include_router(weather.router)
app.include_router(analytics.router)
app.include_router(operations.router)

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Content-Security-Policy": "frame-ancestors 'none'; base-uri 'self'; form-action 'self'; object-src 'none'",
}
REQUEST_TARGET_LIMIT = 4096
REQUESTS_PER_MINUTE = int(environ.get("WEATHER_API_REQUESTS_PER_MINUTE", "1200"))
if REQUESTS_PER_MINUTE < 1:
    raise ValueError("WEATHER_API_REQUESTS_PER_MINUTE must be positive")
_window = -1
_request_count = 0


@app.middleware("http")
async def protect_read_api(request: Request, call_next: RequestResponseEndpoint) -> Response:
    global _window, _request_count

    target_size = len(request.scope.get("raw_path") or request.url.path.encode())
    query_size = len(request.scope["query_string"])
    if target_size + query_size > REQUEST_TARGET_LIMIT:
        headers = {**SECURITY_HEADERS, "X-Weather-Version": WEATHER_VERSION}
        return JSONResponse(status_code=414, content={"detail": "Request target too long"}, headers=headers)

    now = monotonic()
    window = int(now // 60)
    if window != _window:
        _window, _request_count = window, 0
    if _request_count >= REQUESTS_PER_MINUTE:
        headers = {**SECURITY_HEADERS, "Retry-After": str(ceil((window + 1) * 60 - now)),
                   "X-Weather-Version": WEATHER_VERSION}
        return JSONResponse(status_code=429, content={"detail": "Too many requests"}, headers=headers)
    _request_count += 1
    response = await call_next(request)
    response.headers.update(SECURITY_HEADERS)
    response.headers["X-Weather-Version"] = WEATHER_VERSION
    return response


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


@app.get("/version", response_model=VersionInfo, tags=["Operations"])
def version(response: Response):
    response.headers["Cache-Control"] = "no-store"
    return {"version": WEATHER_VERSION, "service": "api"}