from sqlmodel import Field, SQLModel, Relationship
from enum import Enum
from typing import Optional
from app.date_utils import now_datetime_tz
from datetime import datetime
import uuid

class ParkUsers(SQLModel, table=True):
    __tablename__ = "park_users"
    user_id: uuid.UUID | None = Field(default=None, foreign_key="user.id", primary_key=True)
    park_id: uuid.UUID | None = Field(default=None, foreign_key="park.id", primary_key=True)
    # user: "User" = Relationship(back_populates="roles")
    # parl: "Park" = Relationship(back_populates="park_users")
    owner_id: uuid.UUID | None = Field(default=None, index=True, foreign_key="user.id")
    created_by: Optional["User"] = Relationship(sa_relationship_kwargs={"foreign_keys": "[ParkUsers.owner_id]"})
    created_at: datetime | None  = Field(default_factory=now_datetime_tz)
    modifier_id: uuid.UUID | None = Field(default=None, index=True, foreign_key="user.id")
    updated_by: Optional["User"] = Relationship(sa_relationship_kwargs={"foreign_keys": "[ParkUsers.modifier_id]"})
    updated_at: datetime | None  = Field(default_factory=now_datetime_tz)