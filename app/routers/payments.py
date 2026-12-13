from fastapi import FastAPI, Query, Path, Depends, HTTPException, status, APIRouter, Header, Form, Body, File, UploadFile
from pydantic import BaseModel, AfterValidator, Field
from enum import Enum
from typing import Annotated, Literal
import json
from datetime import datetime, timedelta, timezone
from uuid import UUID
from app.db import engine, Session, get_db, select, col, or_
from app.models import User, Park, UserRole, UserRoles, UserPermission, File as FileUpload
from app.utils import FilterParams, get_current_user, get_user_permissions, PERMISSION_RESOURCES, SECRET_KEY, ALGORITHM, ACCESS_TOKEN_EXPIRE_MINUTES, upload_file, get_datetime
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