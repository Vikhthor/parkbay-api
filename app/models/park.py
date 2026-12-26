from sqlmodel import Field, SQLModel, Relationship
from enum import Enum
from typing import Optional
from app.date_utils import now_datetime_tz
from datetime import datetime, time
import uuid
from sqlalchemy import CheckConstraint, Column, Double, Text, Index, func
from .park_users import ParkUsers

class Status(str, Enum):
    open = "Open"
    closed = "Closed"

class Park(SQLModel, table=True):
    __table_args__ = (
        CheckConstraint("latitude BETWEEN -90 AND 90", name="latitude_range"),
        CheckConstraint("longitude BETWEEN -180 AND 180", name="longitude_range"),
        # Composite index used by the bounding-box prefilter below
        Index("ix_location_latitude_longitude", "latitude", "longitude"),
    )
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    park_name: str
    brand_icon: "File" = Relationship(
        sa_relationship_kwargs={
            "primaryjoin": (
                "and_(Park.id == foreign(File.record_id), "
                "File.record_type == 'Park', "
                "File.record_field == 'brand_icon')"
            ),
            "viewonly": True
        }
    )
    logo: "File" = Relationship(
        sa_relationship_kwargs={
            "primaryjoin": (
                "and_(Park.id == foreign(File.record_id), "
                "File.record_type == 'Park', "
                "File.record_field == 'logo')"
            ),
            "viewonly": True
        }
    )
    images: list["File"] = Relationship(
        sa_relationship_kwargs={
            "primaryjoin": (
                "and_(Park.id == foreign(File.record_id), "
                "File.record_type == 'Park', "
                "File.record_field == 'images')"
            ),
            "viewonly": True,
            "uselist": True,
        }
    )
    email: str | None = Field(default=None)
    phone: str | None = Field(default=None)
    address: str
    city: str | None = Field(default=None)
    state: str | None = Field(default=None)
    country: str
    latitude: float = Field(default=0, sa_column=Column(Double, nullable=False))
    longitude: float = Field(default=0, sa_column=Column(Double, nullable=False))
    users: list["User"] = Relationship(back_populates="park", sa_relationship_kwargs={"foreign_keys": "[User.park_id]"}) # Deprecated
    park_users: list["User"] = Relationship(
        back_populates="parks", 
        link_model=ParkUsers,
        sa_relationship_kwargs={
            "primaryjoin": "Park.id == ParkUsers.park_id",
            "secondaryjoin": "User.id == ParkUsers.user_id",
        }
    )
    enable_2fa: bool | None = Field(default=False)
    rating: float | None = Field(default=0)
    description: str | None = Field(default=None, sa_type=Text)
    rate: float | None = Field(default=0)
    unit_type: str | None = Field(default=None) # minute, hour etc
    opening_time: time | None = Field(default=None)
    closing_time: time | None = Field(default=None)
    minimum_reservation_period: float | None = Field(default=0)
    maximum_reservation_period: float | None = Field(default=0)
    grace_period: float | None = Field(default=0)
    grace_period_unit_type: str | None = Field(default=None) # minutes, hours etc
    overstay_penalty_rate: float | None = Field(default=0)
    overstay_penalty_unit_type: str | None = Field(default=None) # minutes, hours etc
    penalty_fee_limit: float | None = Field(default=0)
    reviews: list["ParkReview"] = Relationship(sa_relationship_kwargs={"foreign_keys": "[ParkReview.park_id]"})
    reservations: list["Reservation"] = Relationship(back_populates="park")
    # wallet_id: uuid.UUID | None = Field(default=None, index=True, foreign_key="wallet.id")
    wallet: Optional["Wallet"] = Relationship(
        back_populates="park",
        sa_relationship_kwargs={
            "uselist": False,
            "foreign_keys": "[Wallet.park_id]"
        },  # one-to-one, not a list
    )
    status: Status | None = Field(default="Open")
    is_active: bool | None = Field(default=True)
    total_capacity: float | None = Field(default=0)
    supported_vehicle_types: str | None = Field(default=None)
    amenities: str | None = Field(default=None)
    owner_id: uuid.UUID | None = Field(default=None, index=True, foreign_key="user.id")
    created_by: Optional["User"] = Relationship(sa_relationship_kwargs={"foreign_keys": "[Park.owner_id]"})
    created_at: datetime | None  = Field(default_factory=now_datetime_tz)
    modifier_id: uuid.UUID | None = Field(default=None, index=True, foreign_key="user.id")
    updated_by: Optional["User"] = Relationship(sa_relationship_kwargs={"foreign_keys": "[Park.modifier_id]"})
    updated_at: datetime | None  = Field(default_factory=now_datetime_tz)