"""Query and response contracts for analytics and weather operations."""

from datetime import date, datetime
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .weather import CITY_ID_PATTERN, Page

CitySlug = Annotated[str, Field(min_length=1, max_length=80, pattern=CITY_ID_PATTERN)]
Region = Annotated[str, Field(min_length=1, max_length=100)]
Scope = Literal["national", "regional"]
Extreme = Literal["coldest", "hottest"]
Dataset = Literal["weather_current", "weather_forecast", "weather_history", "air_quality"]
DataStatus = Literal["fresh", "stale", "future", "missing"]
RunStatus = Literal["success", "partial", "failed", "quota_exceeded", "running", "interrupted", "not_run"]


class DateFilters(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    day: date | None = Field(default=None, description="Exact local calendar date")
    start: date | None = Field(default=None, description="First local calendar date, inclusive")
    end: date | None = Field(default=None, description="Last local calendar date, inclusive")

    @model_validator(mode="after")
    def validate_period(self) -> Self:
        if self.day is not None and (self.start is not None or self.end is not None):
            raise ValueError("Choose day or a start and end range")
        if (self.start is None) != (self.end is None):
            raise ValueError("Provide both start and end")
        if self.start is not None and self.end is not None:
            if not 0 <= (self.end - self.start).days < 31:
                raise ValueError("Choose 1 to 31 local calendar days in order")
        return self

    def bounds(self) -> tuple[date, date] | None:
        if self.day is not None:
            return self.day, self.day
        if self.start is not None and self.end is not None:
            return self.start, self.end
        return None


class RegionalFilters(DateFilters):
    region: Region | None = None


class ExtremeFilters(RegionalFilters):
    scope: Scope | None = None
    extreme: Extreme | None = None

    @model_validator(mode="after")
    def validate_scope(self) -> Self:
        if self.scope == "national" and self.region is not None:
            raise ValueError("A region requires regional scope")
        return self


class ComparisonFilters(DateFilters):
    city_id: list[CitySlug] = Field(min_length=2, max_length=10, description="Repeat for each distinct city ID")

    @model_validator(mode="after")
    def validate_cities(self) -> Self:
        if len(set(self.city_id)) != len(self.city_id):
            raise ValueError("Choose distinct city IDs")
        return self


class ArchiveAvailability(BaseModel):
    latest_day: date | None


class NationalWeather(BaseModel):
    local_date: date
    cities_available: int
    mean_temperature_c: float
    min_temperature_c: float
    max_temperature_c: float


class WeatherExtreme(BaseModel):
    local_date: date
    scope: Scope
    region: str | None
    extreme: Extreme
    location_id: str
    city: str
    temperature_c: float


class ComparisonDay(BaseModel):
    local_date: date
    hours_available: int
    temperature_hours: int
    complete_day: bool
    min_temperature_c: float | None
    mean_temperature_c: float | None
    max_temperature_c: float | None
    regional_mean_temperature_c: float | None
    regional_cities_available: int | None
    temperature_vs_region_c: float | None
    baseline_days: int | None
    baseline_temperature_c: float | None
    temperature_deviation_c: float | None
    is_temperature_anomaly: bool | None


class ComparisonCurrent(BaseModel):
    valid_at: datetime
    retrieved_at: datetime
    source: str
    temperature_c: float | None
    status: Literal["fresh", "stale", "unavailable"]


class ComparisonCity(BaseModel):
    location_id: str
    city: str
    region: str
    timezone: str
    current: ComparisonCurrent | None
    daily: list[ComparisonDay]


class WeatherComparison(BaseModel):
    start: date | None
    end: date | None
    cities: list[ComparisonCity]


class PipelineRun(BaseModel):
    pipeline_name: str
    run_id: UUID | None
    status: RunStatus
    started_at: datetime | None
    finished_at: datetime | None
    duration_seconds: float | None
    last_success_at: datetime | None
    records_received: int | None
    records_inserted: int | None
    records_updated: int | None
    records_unchanged: int | None
    cities_requested: int | None
    cities_succeeded: int | None
    error_count: int | None


class PipelineStatus(BaseModel):
    status: Literal["ok", "degraded"]
    pipelines: list[PipelineRun]


class FreshnessFilters(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    city_id: CitySlug | None = None
    dataset: Dataset | None = None
    status: DataStatus | None = None
    limit: int = Field(default=100, ge=1, le=100)
    offset: int = Field(default=0, ge=0, le=10000)


class FreshnessRow(BaseModel):
    location_id: str
    city: str
    region: str
    dataset: Dataset
    data_at: datetime | None
    max_age_minutes: int
    age_minutes: float | None
    status: DataStatus


class FreshnessPage(Page[FreshnessRow]):
    counts: dict[DataStatus, int]
