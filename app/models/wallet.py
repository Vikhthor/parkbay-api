from sqlmodel import Field, SQLModel, Relationship
from enum import Enum
from typing import Optional
from app.date_utils import now_datetime_tz
from datetime import datetime
import uuid
from .user import User
from .park import Park

class Currency(str, Enum):
    ngn = "NGN"

class WalletType(str, Enum):
    user = "User"
    park = "Park"
    reserved = "Reserved"

class Wallet(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    wallet_type: WalletType | None = Field(default="User")
    ledger_balance: float | None = Field(default=0)
    available_balance: float | None = Field(default=0)
    currency: Currency | None = Field(default="NGN")
    transactions: list["WalletTransaction"] = Relationship(
        sa_relationship_kwargs={
            "primaryjoin": (
                "or_(Wallet.id == WalletTransaction.debit_wallet_id, "
                "Wallet.id == WalletTransaction.credit_wallet_id)"
            ),
            "foreign_keys": "[WalletTransaction.debit_wallet_id, WalletTransaction.credit_wallet_id]",
            "viewonly": True,
            "order_by": "WalletTransaction.created_at.desc()",  # if you have that column
        },
    )
    user_id: uuid.UUID | None = Field(default=None, unique=True, index=True, foreign_key="user.id")
    user: Optional[User] = Relationship(back_populates="wallet", sa_relationship_kwargs={"foreign_keys": "[Wallet.user_id]"})
    park_id: uuid.UUID | None = Field(default=None, unique=True, index=True, foreign_key="park.id")
    park: Optional[Park] = Relationship(back_populates="wallet", sa_relationship_kwargs={"foreign_keys": "[Wallet.park_id]"})
    reference: str | None = Field(default=None)
    bank_name: str | None = Field(default=None)
    account_name: str | None = Field(default=None)
    account_number: str | None = Field(default=None)
    enable_payout: bool | None = Field(default=True)
    enable_payout_notification: bool | None = Field(default=True)
    owner_id: uuid.UUID | None = Field(default=None, index=True, foreign_key="user.id")
    created_by: Optional["User"] = Relationship(sa_relationship_kwargs={"foreign_keys": "[Wallet.owner_id]"})
    created_at: datetime | None  = Field(default_factory=now_datetime_tz)
    modifier_id: uuid.UUID | None = Field(default=None, index=True, foreign_key="user.id")
    updated_by: Optional["User"] = Relationship(sa_relationship_kwargs={"foreign_keys": "[Wallet.modifier_id]"})
    updated_at: datetime | None  = Field(default_factory=now_datetime_tz)