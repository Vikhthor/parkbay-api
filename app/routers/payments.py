from fastapi import FastAPI, Request, Query, Path, Depends, HTTPException, status, APIRouter, Header, Form, Body, File, UploadFile
from pydantic import BaseModel, AfterValidator, Field
from enum import Enum
from typing import Annotated, Literal
import json
from datetime import datetime, timedelta, timezone
from uuid import UUID
from app.db import engine, Session, get_db, select, col, or_
from app.models import Wallet, WalletTransaction, Reservation, File as FileUpload
from app.utils import FilterParams, _dict, get_user_permissions, PERMISSION_RESOURCES, SECRET_KEY, ALGORITHM, ACCESS_TOKEN_EXPIRE_MINUTES, upload_file, get_datetime
from app.banks import get_bank
from app.payment_gateway import get_payment_gateway
import requests
# Webhook, Payment URL, Callbacks, Gateway APIs etc

router = APIRouter(
    prefix="/v1/payments",
    tags=["payments"],
    responses={404: {"description": "Payment not found"}},
)

class BankAccount(BaseModel):
    bank_name: str
    account_number: str

@router.get("/resolve-account")
async def resolve_account(
    bank_name: Annotated[str, Query(title="The bank name")],
    account_number: Annotated[str, Query(title="The account_number")],
    # db: Annotated[Session, Depends(get_db)]
):
    """
       Get bank account name
    """
    payment_gateway = get_payment_gateway()
    if not payment_gateway:
        raise HTTPException(status_code=404, detail="Payment not found")

    bank_data = get_bank(bank_name)
    account_data = payment_gateway.resolve_account(
        bank_data.code,
        account_number
    )
    return account_data

class WalletTransactionFilterParams(FilterParams):
    user_id: UUID | None = None
    park_id: UUID | None = None

class WalletTransactionModel(BaseModel):
    model_config = {"extra": "forbid"}
    park_id: UUID | None = None

class EyoWebhookModel(BaseModel):
    model_config = {"extra": "allow"}
    status: str | None = None

@router.post("/webhook/eyo")
async def handle_eyo_webhook(
    payload: EyoWebhookModel,
    request: Request,
    db: Annotated[Session, Depends(get_db)]
):
    print("Eyo Webhook: ", payload)
    return {"status": "success"}
    
class PaystackWebhookModel(BaseModel):
    model_config = {"extra": "allow"}
    event: str

@router.post("/webhook/paystack")
async def handle_paystack_webhook(
    payload: PaystackWebhookModel, 
    request: Request,
    db: Annotated[Session, Depends(get_db)]
):
    whitelisted_ips = ["52.31.139.75","52.49.173.169","52.214.14.220"]
    client_ip = request.client.host
    if client_ip not in whitelisted_ips:
        raise HTTPException(status_code=403, detail="Forbidden")

    webhook_data = _dict(payload.data)
    print("Paystack Webhook", payload)
    if payload.event == "charge.success":
        # Create wallet txn crediting park's ledger balance and debit wallet pool instead of user wallet and reference reservation
        txn_status = webhook_data.status
        currency = webhook_data.currency or "NGN"
        debit_wallet = get_wallet(db, currency, "fund")
        credit_wallet = None
        metadata = webhook_data.metadata
        reference_type = "reservation"
        if metadata:
            reference_type = metadata.get("reference_type") or "reservation"
        if reference_type == "reservation":
            reservation = db.get(Reservation, webhook_data.reference)
            credit_wallet = get_wallet(db, currency, "park", park_id=reservation.park.id)

        txn_data = {
            "debit_wallet": debit_wallet,
            "credit_wallet": credit_wallet,
            "amount": webhook_data.amount/100,
            "status": txn_status,
            "reference": webhook_data.reference,
            "gateway_provider": "Paystack",
            "gateway_reference": webhook_data.id,
            "currency": currency,
            "reference_type": reference_type,
            "payment_channel": webhook_data.channel,
            "paid_at": webhook_data.paid_at
        }
        create_transaction(db, **txn_data)
        if reference_type == "reservation" and txn_status == "success":
            reservation.payment_status = "Paid"
            reservation.payment_method = "Online"
            db.add(reservation)
            db.commit()

    elif payload.event.startswith("charge.dispute"):
        pass
    elif payload.event == "transfer.success":
        pass
    elif payload.event == "transfer.failed":
        pass
    elif payload.event == "transfer.reversed":
        pass

def get_wallet(db, currency="NGN", wallet_type="user", user_id=None, park_id=None):
    wallet = None
    if wallet_type == "user":
        wallet = db.exec(select(Wallet).where(
            Wallet.wallet_type == "User",
            Wallet.user_id == user_id,
            Wallet.currency == currency
        )).first()
        if not wallet:
            wallet = Wallet(
                wallet_type = "User",
                user_id = user_id,
                currency = currency
            )

    if wallet_type == "park":
        wallet = db.exec(select(Wallet).where(
            Wallet.wallet_type == "Park",
            Wallet.park_id == park_id,
            Wallet.currency == currency
        )).first()
        if not wallet:
            wallet = Wallet(
                wallet_type = "Park",
                park_id = park_id,
                currency = currency
            )
    
    if wallet_type == "fund":
        wallet = db.exec(select(Wallet).where(
            Wallet.wallet_type == "Reserved",
            Wallet.reference == "Fund",
            Wallet.currency == currency
        )).first()
        if not wallet:
            wallet = Wallet(
                wallet_type = "Reserved",
                reference = "Fund",
                currency = currency
            )
    return wallet

def create_transaction(db, **kwargs):
    description = "Park Reservation"
    ref_type = kwargs.get("reference_type")
    if ref_type:
        ref_type = ref_type.title()
    txn_type = kwargs.get("transaction_type") or "Payment"
    if txn_type == "Payout":
        description = ""
    txn = db.exec(select(WalletTransaction).where(
        WalletTransaction.gateway_provider == "Paystack",
        WalletTransaction.gateway_reference == kwargs.get("gateway_reference")
    )).first()
    if not txn:
        txn = WalletTransaction(
            debit_wallet = kwargs.get("debit_wallet"),
            credit_wallet = kwargs.get("credit_wallet"),
            amount = kwargs.get("amount"),
            fee = 0,
            currency = kwargs.get("currency"),
            description = description,
            bank_name = kwargs.get("bank_name"),
            account_name = kwargs.get("account_name"),
            account_number = kwargs.get("account_number"),
            transaction_type = txn_type,
            reference_type = ref_type,
            reference_id = kwargs.get("reference"),
            status = kwargs.get("status").title(),
            gateway_provider = kwargs.get("gateway_provider"),
            gateway_reference = kwargs.get("gateway_reference"),
            payment_channel = kwargs.get("payment_channel"),
            paid_at = None if not kwargs.get("paid_at") else get_datetime(kwargs.get("paid_at")),
            created_at=get_datetime(),
            updated_at=get_datetime()
        )
    else:
        txn.status = kwargs.get("status").title()
        txn.paid_at = None if not kwargs.get("paid_at") else get_datetime(kwargs.get("paid_at"))
    
    db.add(txn)
    db.commit()