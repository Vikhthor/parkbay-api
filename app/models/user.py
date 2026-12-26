from sqlmodel import Field, SQLModel, Relationship
from enum import Enum
from typing import Optional
from app.date_utils import now_datetime_tz
from datetime import datetime
import uuid
from .park import Park
from .user_roles import UserRoles
from .park_users import ParkUsers

class UserType(str, Enum):
    customer = "Customer"
    security = "Security"
    operator = "Operator"

class User(SQLModel, table=True):
    # id: int | None = Field(default=None, primary_key=True)
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    first_name: str
    last_name: str
    full_name: str | None = Field(default=None)
    email: str = Field(unique=True, index=True)
    phone: str = Field(unique=True, index=True)
    image: "File" = Relationship(
        sa_relationship_kwargs={
            "primaryjoin": (
                "and_(User.id == foreign(File.record_id), "
                "File.record_type == 'User', "
                "File.record_field == 'image')"
            ),
            "viewonly": True
        }
    )
    user_type: UserType
    roles: list["UserRole"] = Relationship(
        back_populates="users", 
        link_model=UserRoles,
        sa_relationship_kwargs={
            "primaryjoin": "User.id == UserRoles.user_id",
            "secondaryjoin": "UserRole.id == UserRoles.role_id",
        }
    )
    parks: list[Park] = Relationship(
        back_populates="park_users", 
        link_model=ParkUsers,
        sa_relationship_kwargs={
            "primaryjoin": "User.id == ParkUsers.user_id",
            "secondaryjoin": "Park.id == ParkUsers.park_id",
        }
    )
    is_online: bool | None = Field(default=False)
    park_id: uuid.UUID | None = Field(default=None, index=True, foreign_key="park.id") # Deprecated
    park: Park | None = Relationship(back_populates="users", sa_relationship_kwargs={"foreign_keys": "[User.park_id]"}) # Deprecated
    vehicles: list["Vehicle"] = Relationship(back_populates="user", sa_relationship_kwargs={"foreign_keys": "[Vehicle.user_id]"})
    # wallet_id: uuid.UUID | None = Field(default=None, index=True, foreign_key="wallet.id")
    wallet: Optional["Wallet"] = Relationship(
        back_populates="user",
        sa_relationship_kwargs={
            "uselist": False,
            "foreign_keys": "[Wallet.user_id]"
        },  # one-to-one, not a list
    )
    disabled: bool | None = Field(default=None)
    password: str | None = Field(default=None)
    active: bool | None = Field(default=True)
    last_login: str | None  = Field(default=None)
    owner_id: uuid.UUID | None = Field(default=None, index=True, foreign_key="user.id")
    created_by: Optional["User"] = Relationship(sa_relationship_kwargs={"foreign_keys": "[User.owner_id]"})
    created_at: datetime | None  = Field(default_factory=now_datetime_tz)
    modifier_id: uuid.UUID | None = Field(default=None, index=True, foreign_key="user.id")
    updated_by: Optional["User"] = Relationship(sa_relationship_kwargs={"foreign_keys": "[User.modifier_id]"})
    updated_at: datetime | None  = Field(default_factory=now_datetime_tz)