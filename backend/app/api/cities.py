"""Read the configured active city registry."""

from fastapi import APIRouter

from .. import repository
from ..schemas.weather import ApiError, City, CityId, Page, PageQuery
from ..services.weather import require_city

router = APIRouter(
    prefix="/api/v1/cities",
    tags=["Cities"],
    responses={503: {"model": ApiError, "description": "Warehouse unavailable"}},
)


@router.get("", response_model=Page[City])
def list_cities(filters: PageQuery):
    return repository.city_page(filters)


@router.get(
    "/{city_id}", response_model=City,
    responses={404: {"model": ApiError, "description": "City not found"}},
)
def city_detail(city_id: CityId):
    return require_city(city_id)
