from sqlmodel import Field, SQLModel, Relationship
from enum import Enum
from typing import Optional
from app.date_utils import now_datetime_tz
from datetime import datetime
import uuid
from .user import User
from .park import Park
from .reservation import Reservation

class ParkReview(SQLModel, table=True):
    __tablename__ = "park_review"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    rating: float | None = Field(default=1)
    comment: str | None = Field(default=None)
    reservation_id: uuid.UUID | None = Field(default=None, index=True, foreign_key="reservation.id")
    reservation: Reservation | None = Relationship(sa_relationship_kwargs={"foreign_keys": "[ParkReview.reservation_id]"})
    park_id: uuid.UUID | None = Field(default=None, index=True, foreign_key="park.id")
    park: Park | None = Relationship(back_populates="reviews", sa_relationship_kwargs={"foreign_keys": "[ParkReview.park_id]"})
    owner_id: uuid.UUID | None = Field(default=None, index=True, foreign_key="user.id")
    created_by: Optional["User"] = Relationship(sa_relationship_kwargs={"foreign_keys": "[ParkReview.owner_id]"})
    created_at: datetime | None  = Field(default_factory=now_datetime_tz)
    modifier_id: uuid.UUID | None = Field(default=None, index=True, foreign_key="user.id")
    updated_by: Optional["User"] = Relationship(sa_relationship_kwargs={"foreign_keys": "[ParkReview.modifier_id]"})
    updated_at: datetime | None  = Field(default_factory=now_datetime_tz)