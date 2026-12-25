"""Public response contracts for the warehouse API."""

from datetime import date, datetime
from typing import Annotated, Generic, Literal, TypeVar

from fastapi import Path, Query
from pydantic import BaseModel, ConfigDict, Field

CITY_ID_PATTERN = r"^[a-z0-9]+(?:-[a-z0-9]+)*$"
CityId = Annotated[str, Path(max_length=80, pattern=CITY_ID_PATTERN)]
Freshness = Literal["fresh", "stale", "unavailable"]
Reading = str | float | int | None
Item = TypeVar("Item")


class PageFilters(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    region: str | None = Field(default=None, min_length=1, max_length=100, description="Exact region name, ignoring case")
    q: str | None = Field(default=None, min_length=1, max_length=80, description="Part of the city name or ID, ignoring case")
    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0, le=10000)


PageQuery = Annotated[PageFilters, Query()]


class Page(BaseModel, Generic[Item]):
    items: list[Item]
    total: int
    limit: int
    offset: int


class City(BaseModel):
    location_id: str
    city: str
    region: str
    timezone: str
    latitude: float
    longitude: float


class CurrentWeather(BaseModel):
    location_id: str
    city: str
    region: str
    timezone: str
    status: Freshness
    valid_at: datetime | None
    retrieved_at: datetime | None
    source: str | None
    interval_seconds: int | None
    readings: dict[str, float | int | None] | None


class CurrentWeatherDetail(CurrentWeather):
    units: dict[str, str]


class CurrentWeatherPage(Page[CurrentWeather]):
    units: dict[str, str]


class HourlyPoint(BaseModel):
    valid_at: datetime
    readings: dict[str, Reading]


class DailyPoint(BaseModel):
    local_date: date
    timezone: str
    readings: dict[str, Reading]


class Forecast(BaseModel):
    location_id: str
    source: str
    retrieved_at: datetime
    hourly: list[HourlyPoint]
    daily: list[DailyPoint]


class ForecastDetail(Forecast):
    status: Freshness
    hourly_units: dict[str, str]
    daily_units: dict[str, str]


class HistoryPoint(HourlyPoint):
    source: str
    model: str
    retrieved_at: datetime


class History(BaseModel):
    location_id: str
    start: date
    end: date
    expected_hours: int
    available_hours: int
    hourly: list[HistoryPoint]


class HistoryDetail(History):
    source: str
    model: str
    coverage: Literal["complete", "partial", "unavailable"]
    units: dict[str, str]


class AirQualityPoint(HourlyPoint):
    retrieved_at: datetime
    european_aqi_category: str | None


class AirQuality(BaseModel):
    location_id: str
    domain: str
    source: str
    attribution: dict[str, str]
    current: AirQualityPoint | None
    hourly: list[AirQualityPoint]


class AirQualityDetail(AirQuality):
    status: Freshness
    units: dict[str, str]


class AirQualitySummary(BaseModel):
    location_id: str
    city: str
    region: str
    timezone: str
    status: Freshness
    current: AirQualityPoint | None


class AirQualityPage(Page[AirQualitySummary]):
    domain: str
    source: str
    attribution: dict[str, str]
    units: dict[str, str]


class RegionalWeather(BaseModel):
    region: str
    local_date: date
    cities_available: int
    mean_temperature_c: float
    min_temperature_c: float
    max_temperature_c: float


class ServiceStatus(BaseModel):
    status: Literal["ok", "ready"]


class VersionInfo(BaseModel):
    version: str
    service: Literal["api"]


class ApiError(BaseModel):
    detail: str
