"""Weather and air-quality routes with compatibility for the original endpoint paths."""

from datetime import date
from typing import Annotated, Any

from fastapi import APIRouter, Query, Response

from ..schemas.analytics import ComparisonFilters, WeatherComparison
from ..schemas.weather import (
    AirQuality,
    AirQualityDetail,
    AirQualityPage,
    ApiError,
    CityId,
    CurrentWeather,
    CurrentWeatherDetail,
    CurrentWeatherPage,
    Forecast,
    ForecastDetail,
    History,
    HistoryDetail,
    PageQuery,
)
from ..services import weather

router = APIRouter(responses={503: {"model": ApiError, "description": "Warehouse unavailable"}})
CITY_ERRORS: dict[int | str, dict[str, Any]] = {404: {"model": ApiError, "description": "City or forecast unavailable"}}


@router.get("/v1/weather/current", response_model=list[CurrentWeather], tags=["Compatibility"])
def all_current(response: Response):
    response.headers["Cache-Control"] = "no-store"
    return weather.all_current()


@router.get("/api/v1/weather/current", response_model=CurrentWeatherPage, tags=["Weather"])
def current_weather_page(filters: PageQuery, response: Response):
    response.headers["Cache-Control"] = "no-store"
    return weather.current_page(filters)


@router.get("/v1/weather/current/{city_id}", response_model=CurrentWeather, tags=["Compatibility"])
@router.get(
    "/api/v1/weather/current/{city_id}", response_model=CurrentWeatherDetail,
    tags=["Weather"], responses=CITY_ERRORS,
)
def city_current(response: Response, city_id: CityId):
    response.headers["Cache-Control"] = "no-store"
    return weather.city_current(city_id)


@router.get("/v1/weather/forecast/{city_id}", response_model=Forecast, tags=["Compatibility"])
@router.get(
    "/api/v1/weather/forecast/{city_id}", response_model=ForecastDetail,
    tags=["Weather"], responses=CITY_ERRORS,
)
def city_forecast(city_id: CityId):
    return weather.city_forecast(city_id)


@router.get("/v1/weather/history/{city_id}", response_model=History, tags=["Compatibility"])
@router.get(
    "/api/v1/weather/history/{city_id}", response_model=HistoryDetail,
    tags=["Weather"], responses=CITY_ERRORS,
)
def city_history(
    city_id: CityId,
    start: Annotated[date, Query(description="First UTC date, inclusive")],
    end: Annotated[date, Query(description="Last UTC date, inclusive")],
):
    return weather.city_history(city_id, start, end)


@router.get(
    "/api/v1/weather/compare", response_model=WeatherComparison,
    tags=["Weather"], responses={404: {"model": ApiError, "description": "City not found"}},
)
def compare_weather(filters: Annotated[ComparisonFilters, Query()], response: Response):
    response.headers["Cache-Control"] = "no-store"
    return weather.compare_cities(filters.city_id, filters.bounds())


@router.get("/api/v1/air-quality", response_model=AirQualityPage, tags=["Air quality"])
def air_quality_page(filters: PageQuery, response: Response):
    response.headers["Cache-Control"] = "no-store"
    return weather.air_quality_page(filters)


@router.get("/v1/weather/air-quality/{city_id}", response_model=AirQuality, tags=["Compatibility"])
@router.get(
    "/api/v1/air-quality/{city_id}", response_model=AirQualityDetail,
    tags=["Air quality"], responses=CITY_ERRORS,
)
def city_air_quality(city_id: CityId):
    return weather.city_air_quality(city_id)
