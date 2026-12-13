from sqlmodel import Field, SQLModel, Relationship
from enum import Enum
from typing import Optional
from datetime import datetime
from app.date_utils import now_datetime_tz
import uuid
from .user import User

class Amenity(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    amenity_name: str
    owner_id: uuid.UUID | None = Field(default=None, index=True, foreign_key="user.id")
    created_by: Optional["User"] = Relationship(sa_relationship_kwargs={"foreign_keys": "[Amenity.owner_id]"})
    created_at: datetime | None  = Field(default_factory=now_datetime_tz)
    modifier_id: uuid.UUID | None = Field(default=None, index=True, foreign_key="user.id")
    updated_by: Optional["User"] = Relationship(sa_relationship_kwargs={"foreign_keys": "[Amenity.modifier_id]"})
    updated_at: datetime | None  = Field(default_factory=now_datetime_tz)