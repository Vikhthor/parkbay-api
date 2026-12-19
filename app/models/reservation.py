from sqlmodel import Field, SQLModel, Relationship
from enum import Enum
from typing import Optional
from app.date_utils import now_datetime_tz
from datetime import datetime
import uuid
from .user import User
from .park import Park

class CheckInMethod(str, Enum):
    valet = "valet"
    mobile_app = "mobile_app"
    kiosk = "kiosk"

class Status(str, Enum):
    pending = "Pending"
    parked = "Parked"
    reserved = "Reserved"
    completed = "Completed"
    expired = "Expired"

class PaymentStatus(str, Enum):
    paid = "Paid"
    pending = "Pending"
    failed = "Failed"

class PaymentMethod(str, Enum):
    wallet = "Wallet"
    online = "Online"
    cash = "Cash"

class Reservation(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    customer_id: uuid.UUID | None = Field(default=None, index=True, foreign_key="user.id")
    customer: Optional["User"] = Relationship(sa_relationship_kwargs={"foreign_keys": "[Reservation.customer_id]"})
    start_time: datetime
    end_time: datetime
    in_time: datetime | None = Field(default=None)
    out_time: datetime | None = Field(default=None)
    rate: float | None = Field(default=0)
    unit_type: str | None = Field(default=None) # minutes, hours etc
    amount: float | None = Field(default=0)
    overstay_fee: float | None = Field(default=0)
    amount_paid: float | None = Field(default=0)
    transaction_id: uuid.UUID | None = Field(default=None, index=True, foreign_key="wallet_transaction.id")
    transaction: "WalletTransaction" = Relationship(sa_relationship_kwargs={"foreign_keys": "[Reservation.transaction_id]"})
    access_code: str | None = Field(default=None)
    check_in_method: CheckInMethod | None = Field(default=None)
    status: Status
    payment_status: PaymentStatus
    payment_method: PaymentMethod | None = Field(default=None)
    vehicle_id: uuid.UUID = Field(index=True, foreign_key="vehicle.id")
    vehicle: "Vehicle" = Relationship(sa_relationship_kwargs={"foreign_keys": "[Reservation.vehicle_id]"})
    park_id: uuid.UUID | None = Field(default=None, index=True, foreign_key="park.id")
    park: Park | None = Relationship(back_populates="reservations", sa_relationship_kwargs={"foreign_keys": "[Reservation.park_id]"})
    owner_id: uuid.UUID | None = Field(default=None, index=True, foreign_key="user.id")
    created_by: Optional["User"] = Relationship(sa_relationship_kwargs={"foreign_keys": "[Reservation.owner_id]"})
    created_at: datetime | None  = Field(default_factory=now_datetime_tz)
    modifier_id: uuid.UUID | None = Field(default=None, index=True, foreign_key="user.id")
    updated_by: Optional["User"] = Relationship(sa_relationship_kwargs={"foreign_keys": "[Reservation.modifier_id]"})
    updated_at: datetime | None  = Field(default_factory=now_datetime_tz)