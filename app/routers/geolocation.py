from fastapi import FastAPI, Query, Path, Depends, HTTPException, status, APIRouter, Header, Form, Body, File, UploadFile
from pydantic import BaseModel, AfterValidator, Field
from enum import Enum
from typing import Annotated, Literal
from app.utils import FilterParams
from app.geolocation import search_geolocation
from app.config import get_settings

router = APIRouter(
    prefix="/v1/geolocations",
    tags=["parks"],
    responses={404: {"description": "Location not found"}},
)

app_settings = get_settings()

class LocationFilterParams(FilterParams):
    place: str
    gid: str | None = None
    latitude: str | None = None
    longitude: str | None = None
    radius: float | None = None
    limit: int | None = Field(100, gt=0, le=1000)
    order_by: Literal["created_at", "updated_at", "nearest", "nearby"] | None = "created_at"

@router.get("/search")
async def search_location(
    filter_query: Annotated[LocationFilterParams, Query()]
):
    """
       Get filtered parks
    """
    limit = filter_query.limit
    offset = filter_query.offset
    order_by = filter_query.order_by
    lat = filter_query.latitude
    lon = filter_query.longitude
    radius = filter_query.radius or 5000 # 5km
    place = filter_query.place

    locations = search_geolocation(text=place) or []
    return locations