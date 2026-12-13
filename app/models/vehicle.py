from sqlmodel import Field, SQLModel, Relationship
from enum import Enum
from typing import Optional
from app.date_utils import now_datetime_tz
from datetime import datetime
import uuid
from .user import User

class VehicleType(str, Enum):
    car = "Car"
    truck = "Truck"
    motorcycle = "Motorcycle"

class Vehicle(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    license_number: str
    vehicle_model: str
    vehicle_color: str | None = Field(default=None)
    vehicle_type: VehicleType
    user_id: uuid.UUID | None = Field(default=None, index=True, foreign_key="user.id")
    user: User = Relationship(back_populates="vehicles", sa_relationship_kwargs={"foreign_keys": "[Vehicle.user_id]"})
    owner_id: uuid.UUID | None = Field(default=None, index=True, foreign_key="user.id")
    created_by: Optional["User"] = Relationship(sa_relationship_kwargs={"foreign_keys": "[Vehicle.owner_id]"})
    created_at: datetime | None  = Field(default_factory=now_datetime_tz)
    modifier_id: uuid.UUID | None = Field(default=None, index=True, foreign_key="user.id")
    updated_by: Optional["User"] = Relationship(sa_relationship_kwargs={"foreign_keys": "[Vehicle.modifier_id]"})
    updated_at: datetime | None  = Field(default_factory=now_datetime_tz)