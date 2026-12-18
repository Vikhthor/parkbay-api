from fastapi import FastAPI, Query, Path, Depends, HTTPException, status, APIRouter, Header
from pydantic import BaseModel, AfterValidator, Field
from enum import Enum
from typing import Annotated, Literal
import random
from datetime import datetime
from uuid import UUID
from app.db import engine, Session, get_db, select, col, or_
from app.models import Vehicle, User
from app.utils import FilterParams, get_current_user, get_datetime

class VehicleFilterParams(FilterParams):
    vehicle_type: UUID | None = None

class VehicleModel(BaseModel):
    model_config = {"extra": "forbid"}
    license_number: str
    vehicle_model: str
    vehicle_color: str | None = None
    vehicle_type: str


router = APIRouter(
    prefix="/v1/vehicles",
    tags=["vehicles"],
    # dependencies=[Depends(get_token_header)],
    responses={404: {"description": "Vehicle not found"}},
)

@router.get("/{vehicle_id}")
async def get_vehicle(
    vehicle_id: Annotated[UUID, Path(title="The ID of the vehicle to get")],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)]
):
    """
       Get single vehicle
    """
    vehicle = db.exec(select(Vehicle).where(
        Vehicle.id == vehicle_id,
        Vehicle.user_id == current_user.id
    )).first()
    if not vehicle:
        raise HTTPException(status_code=404, detail="Vehicle not found")
    resp_data = {
        **vehicle.model_dump(),
        "created_by": vehicle.created_by
    }
    return resp_data

@router.get("/")
async def get_vehicles(
    filter_query: Annotated[VehicleFilterParams, Query()],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)]
):
    """
       Get filtered vehicles
    """
    limit = filter_query.limit
    offset = filter_query.offset
    if filter_query.page and not offset:
        offset = limit*(filter_query.page - 1)
    statement = select(Vehicle).where(
        Vehicle.user_id == current_user.id
    ).offset(offset).limit(limit)

    vehicles = db.exec(statement).all()
    resp_data = [{
        **vehicle.model_dump(),
        "created_by": vehicle.created_by
    } for vehicle in vehicles]
    return resp_data

@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_vehicle(
    vehicle: VehicleModel,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)]
) -> Vehicle:
    """
       Create new vehicle
    """
    new_vehicle = Vehicle(
        license_number=vehicle.license_number,
        vehicle_model=vehicle.vehicle_model,
        vehicle_color=vehicle.vehicle_color,
        vehicle_type=vehicle.vehicle_type,
        user_id=current_user.id,
        owner_id=current_user.id,
        modifier_id=current_user.id,
        created_at=get_datetime(),
        updated_at=get_datetime()
    )
    db.add(new_vehicle)
    db.commit()
    db.refresh(new_vehicle)
    return new_vehicle

@router.put("/{vehicle_id}", status_code=status.HTTP_200_OK)
async def update_vehicle(
    vehicle_id: Annotated[UUID, Path(title="The ID of the vehicle to update")],
    vehicle: VehicleModel,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)]
) -> Vehicle:
    """
        Update existing vehicle
    """
    current_vehicle = db.get(Vehicle, vehicle_id)
    if not current_vehicle:
        raise HTTPException(status_code=404, detail="Vehicle not found")
    
    vehicle_dict = vehicle.model_dump(exclude_unset=True)
    for k, v in vehicle_dict.items():
        if k == 'user_id':
            continue
        current_vehicle.sqlmodel_update({k: v})
    current_vehicle.updated_at = get_datetime()
    current_vehicle.modifier_id = current_user.id
    db.add(current_vehicle)
    db.commit()
    db.refresh(current_vehicle)
    return current_vehicle