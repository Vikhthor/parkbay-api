from sqlmodel import Field, SQLModel, Relationship
from enum import Enum
from typing import Optional
from app.date_utils import now_datetime_tz
from datetime import datetime
import uuid
from .wallet import Wallet
from .user import User

class TransactionType(str, Enum):
    payment = "Payment"
    payout = "Payout"

class TransactionStatus(str, Enum):
    pending = "Pending"
    success = "Success"
    failed = "Failed"

class ReferenceType(str, Enum):
    reservation = "Reservation"

class Currency(str, Enum):
    ngn = "NGN"

class WalletTransaction(SQLModel, table=True):
    __tablename__ = "wallet_transaction"
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    debit_wallet_id: uuid.UUID | None = Field(default=None, index=True, foreign_key="wallet.id")
    debit_wallet: Wallet | None = Relationship(back_populates="transactions", sa_relationship_kwargs={"foreign_keys": "[WalletTransaction.debit_wallet_id]"})
    credit_wallet_id: uuid.UUID | None = Field(default=None, index=True, foreign_key="wallet.id")
    credit_wallet: Wallet | None = Relationship(back_populates="transactions", sa_relationship_kwargs={"foreign_keys": "[WalletTransaction.credit_wallet_id]"})
    debit_amount: float | None = Field(default=0)
    credit_amount: float | None = Field(default=0)
    fee: float | None = Field(default=0)
    currency: Currency | None = Field(default="NGN")
    description: str | None = Field(default=None)
    transaction_type: TransactionType
    status: TransactionStatus | None = Field(default="Pending")
    bank_name: str | None = Field(default=None)
    account_name: str | None = Field(default=None)
    account_number: str | None = Field(default=None)
    reference_type: ReferenceType | None = Field(default=None)
    reference_id: uuid.UUID | None = Field(default=None)
    gateway_provider: str | None = Field(default=None)
    gateway_reference: str | None = Field(default=None)
    payment_channel: str | None = Field(default=None)
    paid_at: datetime | None  = Field(default_factory=now_datetime_tz)
    owner_id: uuid.UUID | None = Field(default=None, index=True, foreign_key="user.id")
    created_by: Optional["User"] = Relationship(sa_relationship_kwargs={"foreign_keys": "[WalletTransaction.owner_id]"})
    created_at: datetime | None  = Field(default_factory=now_datetime_tz)
    modifier_id: uuid.UUID | None = Field(default=None, index=True, foreign_key="user.id")
    updated_by: Optional["User"] = Relationship(sa_relationship_kwargs={"foreign_keys": "[WalletTransaction.modifier_id]"})
    updated_at: datetime | None  = Field(default_factory=now_datetime_tz)