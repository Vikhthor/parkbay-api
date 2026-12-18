from fastapi import FastAPI, Query, Path, Depends, HTTPException, status, APIRouter, Header, Form, Body, File, UploadFile
from pydantic import BaseModel, AfterValidator, Field
from enum import Enum
from typing import Annotated, Literal
import json
import math
from datetime import datetime, date, timedelta, timezone, time
from uuid import UUID
from app.db import engine, Session, get_db, select, col, or_, func
from app.models import User, Park, Wallet, Reservation, UserPermission, File as FileUpload
from app.utils import FilterParams, get_current_user, get_user_permissions, PERMISSION_RESOURCES, SECRET_KEY, ALGORITHM, ACCESS_TOKEN_EXPIRE_MINUTES, upload_file, get_datetime
from app.date_utils import now_datetime_tz
from app.payment_gateway import resolve_account
from app.config import get_settings

router = APIRouter(
    prefix="/v1/parks",
    tags=["parks"],
    responses={404: {"description": "Park not found"}},
)

app_settings = get_settings()

EARTH_RADIUS_M = 6_371_000  # mean Earth radius in meters

def distance_expr(lat: float, lon: float, dialect: str):
    """SQL expression for the distance in meters from (lat, lon) to each row."""
    # dialect = app_settings.db_type
    if dialect in ("mysql", "mariadb"):
        # Note: POINT takes (longitude, latitude), the reverse of the usual order
        return func.ST_Distance_Sphere(
            func.Point(col(Park.longitude), col(Park.latitude)),
            func.Point(lon, lat),
        )

    # Portable Haversine fallback (PostgreSQL, SQLite with math functions enabled)
    row_lat = col(Park.latitude)
    row_lon = col(Park.longitude)
    half_dlat = func.radians(row_lat - lat) / 2
    half_dlon = func.radians(row_lon - lon) / 2
    a = func.sin(half_dlat) * func.sin(half_dlat) + (
        func.cos(func.radians(lat))
        * func.cos(func.radians(row_lat))
        * func.sin(half_dlon)
        * func.sin(half_dlon)
    )
    return 2 * EARTH_RADIUS_M * func.asin(func.sqrt(a))


def find_nearby(
    db: Session, lat: float, lon: float, radius_m: float, limit: int = 50
) -> list[tuple[Park, float]]:
    """Parks within radius_m meters, nearest first, as (Park, distance_m) rows."""
    distance = distance_expr(lat, lon, db.get_bind().dialect.name)

    # Bounding box: a cheap, index-friendly filter applied before the exact distance
    dlat = math.degrees(radius_m / EARTH_RADIUS_M)
    dlon = math.degrees(
        radius_m / (EARTH_RADIUS_M * max(math.cos(math.radians(lat)), 1e-6))
    )

    # pylint: disable=no-member
    statement = (
        select(Park, distance.label("distance_m"))
        .where(
            col(Park.latitude).between(lat - dlat, lat + dlat),
            col(Park.longitude).between(lon - dlon, lon + dlon),
            distance <= radius_m,
        )
        .order_by(distance)
        .limit(limit)
    )
    return db.exec(statement).all()


def find_nearest(
    db: Session, lat: float, lon: float, limit: int = 10
) -> list[tuple[Park, float]]:
    """The N closest locations regardless of distance (scans the table)."""
    distance = distance_expr(lat, lon, db.get_bind().dialect.name)
    statement = (
        select(Park, distance.label("distance_m"))
        .order_by(distance)
        .limit(limit)
    )
    return db.exec(statement).all()

# #___________________ USAGE _________________

# results = find_nearby(db, lat=6.5244, lon=3.3792, radius_m=5000, limit=20)

# for location, distance_m in results:
#     print(location.name, round(distance_m))

ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp"}

class ParkFilterParams(FilterParams):
    park_id: UUID | None = None
    latitude: str | None = None
    longitude: str | None = None
    radius: float | None = None
    limit: int | None = Field(100, gt=0, le=1000)
    order_by: Literal["created_at", "updated_at", "nearest", "nearby"] | None = "created_at"

class ParkModel(BaseModel):
    model_config = {"extra": "forbid"}
    park_name: str # user park
    logo: str | None = None
    address: str
    city: str | None = None
    state: str | None = None
    country: str | None = None

class ParkUpdateModel(BaseModel):
    model_config = {"extra": "forbid"}
    park_name: str | None = None
    logo: str | None = None
    address: str | None = None
    city: str | None = None
    state: str | None = None
    description: str | None = None
    amenities: str | None = None
    opening_time: time | None = None
    closing_time: time | None = None
    minimum_reservation_period: float | None = None
    maximum_reservation_period: float | None = None
    total_capacity: int | None = None
    supported_vehicle_types: str | None = None,
    rate: float | None = None
    unit_type: str | None = None
    overstay_penalty_rate: float | None = None
    overstay_penalty_unit_type: str | None = None
    penalty_fee_limit: float | None = None
    grace_period: float | None = None
    grace_period_unit_type: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    is_active: bool | None = None
    bank_name: str | None = None
    account_number: str | None = None

def get_available_slots(park: Park, db):
    statement = select(Reservation).where(
        Reservation.park_id == park.id,
        Reservation.start_time >= now_datetime_tz(),
        Reservation.end_time <= now_datetime_tz()
    )
    reservations = db.exec(statement).all()
    available_slots = max(park.total_capacity - len(reservations),0)
    return available_slots

@router.get("/{park_id}")
async def get_park(
    park_id: Annotated[UUID, Path(title="The ID of the park to get")],
    db: Annotated[Session, Depends(get_db)]
):
    """
       Get single park
    """
    park = db.get(Park, park_id)
    if not park:
        raise HTTPException(status_code=404, detail="Park not found")

    resp_data = {
        **park.model_dump(),
        "available_slots": get_available_slots(park, db),
        "brand_icon": park.brand_icon,
        "images": park.images,
        "reviews": [
            {
                **review.model_dump(), 
                "created_by": review.created_by
            } for review in park.reviews]
    }
    return resp_data

@router.get("/")
async def get_parks(
    filter_query: Annotated[ParkFilterParams, Query()],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)]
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

    parks = []
    if lat and lon:
        if order_by == "nearby":
            parks_dist = find_nearby(db, lat, lon, radius, limit)
            parks = [park for park, distance in parks_dist]
        elif order_by == "nearest":
            parks_dist = find_nearest(db, lat, lon, limit)
            parks = [park for park, distance in parks_dist]
    else:
        if filter_query.page and not offset:
            offset = limit*(filter_query.page - 1)
        statement = select(Park).offset(offset).limit(limit)
        parks = db.exec(statement).all()

    resp_data = [{
        **park.model_dump(),
        "available_slots": get_available_slots(park, db),
        "brand_icon": park.brand_icon,
        "images": park.images,
        "reviews": park.reviews
    } for park in parks]
    return resp_data

def get_park_wallet(park, db):
    park_wallet = db.exec(select(Wallet).where(
        Wallet.wallet_type == "Park",
        Wallet.park_id == park.id
    )).first()
    if not park_wallet:
        park_wallet = Wallet(
            wallet_type = "Park",
            park_id = park.id
        )
    return park_wallet

@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_park(
    park: ParkModel, 
    db: Annotated[Session, Depends(get_db)]
) -> Park:
    """
       Create new park
    """
    park = Park(
        park_name = park.park_name,
        logo = park.logo,
        address = park.address,
        city = park.city,
        state = park.state,
        country = park.country,
        created_at=now_datetime_tz(),
        updated_at=now_datetime_tz()
    )
    db.add(park)
    db.commit()
    db.refresh(park)

    resp_data = {
        **park.model_dump(),
        "brand_icon": park.brand_icon,
        "images": park.images
    }
    return resp_data

@router.put("/{park_id}", status_code=status.HTTP_200_OK)
async def update_park(
    park_id: Annotated[UUID, Path(title="The ID of the park to update")],
    park: ParkUpdateModel, 
    db: Annotated[Session, Depends(get_db)]
) -> Park:
    """
        Update existing park
    """
    current_park = db.get(Park, park_id)
    if not current_park:
        raise HTTPException(status_code=404, detail="Park not found")
    park_dict = park.model_dump(exclude_unset=True)

    bank_name = park_dict.pop("bank_name", None)
    account_number = park_dict.pop("account_number", None)

    for k, v in park_dict.items():
        current_park.sqlmodel_update({k: v})
    current_park.updated_at = now_datetime_tz()

    if bank_name and account_number:
        account_data = resolve_account(bank_name, account_number)
        if not account_data:
            raise HTTPException(status_code=400, detail="Failed to resolve bank account")
        account_name = account_data.get("account_name")
        park_wallet = get_park_wallet(current_park, db)
        park_wallet.sqlmodel_update({
            "bank_name": bank_name,
            "account_number": account_number,
            "account_name": account_name
        })
        db.add(park_wallet)
    
    db.add(current_park)
    db.commit()
    db.refresh(current_park)

    resp_data = {
        **current_park.model_dump(),
        "brand_icon": current_park.brand_icon,
        "images": current_park.images
    }
    return resp_data

@router.put("/upload-image/{park_id}", status_code=status.HTTP_200_OK)
async def upload_profile_image(
    park_id: Annotated[UUID, Path(title="The ID of the user to update")],
    session_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    brand_icon: Annotated[UploadFile | None, File(description="park brand icon image")] = None,
    logo: Annotated[UploadFile | None, File(description="park brand icon image")] = None,
    images: Annotated[UploadFile | None, File(description="park brand icon image")] = None
):
    """
    Upload profile image
    """
    image_types = {
        "brand_icon": brand_icon,
        "logo": logo,
        "images": images
    }

    park = db.get(Park, park_id)
    if not park:
        raise HTTPException(status_code=404, detail="Park not found")

    for field_name, image in image_types.items():
        if not image:
            continue

        if image.content_type not in ALLOWED_TYPES:
            raise HTTPException(status_code=415, detail="Unsupported file type")
        
        file_data = upload_file(image)

        file_upload = FileUpload(
            file_name = file_data.get("filename"),
            file_type = file_data.get("file_type"),
            file_size = file_data.get("file_size"),
            formated_size = file_data.get("formated_size"),
            file_url = file_data.get("url"),
            record_type = "Park",
            record_id = park_id,
            record_field = field_name,
            owner_id = session_user.id
        )
        db.add(file_upload)
    
    park.updated_at = now_datetime_tz()
    park.modifier_id = session_user.id
    db.add(park)
    db.commit()
    db.refresh(park)
    
    resp_data = {
        **park.model_dump(),
        "brand_icon": park.brand_icon,
        "images": park.images
    }
    return resp_data

@router.get("/reserved-time-slots/{park_id}")
async def get_reserved_time_slots(
    park_id: Annotated[UUID, Path(title="The ID of the park to get")],
    db: Annotated[Session, Depends(get_db)]
):
    """
       Get single park
    """
    park = db.get(Park, park_id)
    if not park:
        raise HTTPException(status_code=404, detail="Park not found")

    reservations = db.exec(select(Reservation).where(
        Reservation.park_id == park_id,
        Reservation.start_time >= now_datetime_tz()
    )).all()
    reserved_time_slots = [
        {
            "start_time": reservation.start_time,
            "end_time": reservation.end_time,
        }
        for reservation in reservations
    ]
    return reserved_time_slots