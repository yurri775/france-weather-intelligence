"""Read the curated ERA5 temperature analyses."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from .. import repository
from ..schemas.analytics import (
    ArchiveAvailability, DateFilters, ExtremeFilters, NationalWeather, RegionalFilters, WeatherExtreme,
)
from ..schemas.weather import ApiError, RegionalWeather

router = APIRouter(
    prefix="/api/v1/analytics",
    tags=["Analytics"],
    responses={503: {"model": ApiError, "description": "Warehouse unavailable"}},
)


def require_period(filters: DateFilters) -> tuple[date, date]:
    bounds = filters.bounds()
    if bounds is None:
        raise HTTPException(422, "Provide day or both start and end")
    return bounds


@router.get("/availability", response_model=ArchiveAvailability)
def archive_availability():
    return ArchiveAvailability(latest_day=repository.latest_archive_day())


@router.get("/national", response_model=list[NationalWeather])
def national_weather(filters: Annotated[DateFilters, Query()]):
    return repository.national_weather(*require_period(filters))


@router.get("/regional", response_model=list[RegionalWeather])
def regional_weather(filters: Annotated[RegionalFilters, Query()]):
    start, end = require_period(filters)
    return repository.regional_weather(start, end, filters.region)


@router.get("/extremes", response_model=list[WeatherExtreme])
def weather_extremes(filters: Annotated[ExtremeFilters, Query()]):
    start, end = require_period(filters)
    scope = filters.scope or ("regional" if filters.region is not None else "national")
    return repository.weather_extremes(start, end, scope, filters.region, filters.extreme)
