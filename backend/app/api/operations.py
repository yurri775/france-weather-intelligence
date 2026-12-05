"""Expose the latest ingestion attempts and freshness by city and dataset."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response

from .. import repository
from ..schemas.analytics import FreshnessFilters, FreshnessPage, PipelineStatus
from ..schemas.weather import ApiError

router = APIRouter(
    prefix="/api/v1",
    tags=["Operations"],
    responses={503: {"model": ApiError, "description": "Warehouse unavailable"}},
)


@router.get("/pipeline/status", response_model=PipelineStatus)
def pipeline_status(response: Response):
    response.headers["Cache-Control"] = "no-store"
    runs = repository.pipeline_runs()
    healthy = bool(runs) and all(
        run["status"] == "success" or (run["status"] == "running" and run["last_success_at"] is not None)
        for run in runs
    )
    return {"status": "ok" if healthy else "degraded", "pipelines": runs}


@router.get(
    "/data/freshness",
    response_model=FreshnessPage,
    responses={404: {"model": ApiError, "description": "City not found"}},
)
def data_freshness(filters: Annotated[FreshnessFilters, Query()], response: Response):
    response.headers["Cache-Control"] = "no-store"
    page = repository.data_freshness(filters)
    if not page.pop("city_exists"):
        raise HTTPException(404, "City not found")
    return page
