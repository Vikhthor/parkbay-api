from fastapi import FastAPI, Query, Path, Depends, HTTPException, status, APIRouter, Header
from pydantic import BaseModel, AfterValidator, Field
from enum import Enum
from typing import Annotated, Literal
import random
from datetime import datetime
from uuid import UUID
import random
from app.db import engine, Session, get_db, select, col, or_, func, get_count
from app.models import Reservation, User, Park, Vehicle, ParkReview
from app.utils import FilterParams, get_current_user, get_datetime, cint, flt, getdate
from app.date_utils import now_datetime_tz

class ReservationFilterParams(FilterParams):
    park_id: UUID | None = None
    user_type: str | None = "Customer"
    customer_id: UUID | None = None
    start_time: datetime | None = None
    end_time: datetime | None = None
    status: str | list[str] | None = None

class VehicleModel(BaseModel):
    id: str | None = None
    license_number: str
    vehicle_model: str
    vehicle_color: str | None = None
    vehicle_type: str

class ReservationModel(BaseModel):
    model_config = {"extra": "forbid"}
    customer_id: UUID | None = None
    start_time: datetime
    end_time: datetime
    in_time: datetime | None = None
    out_time: datetime | None = None
    check_in_method: str | None = None
    status: str | None = "Pending"
    payment_status: str | None = None
    amount_paid: float | None = 0
    vehicle_id: UUID | None = None
    vehicle: VehicleModel | None = None
    park_id: UUID

class ReservationUpdateModel(BaseModel):
    in_time: datetime | None = None
    out_time: datetime | None = None
    check_in_method: str | None = None
    status: str | None = None
    vehicle_id: UUID | None = None
    vehicle: VehicleModel | None = None

class ReviewModel(BaseModel):
    rating: float | None = 1
    comment: str | None = None

router = APIRouter(
    prefix="/v1/reservations",
    tags=["reservations"],
    # dependencies=[Depends(get_token_header)],
    responses={404: {"description": "Reservation not found"}},
)

@router.get("/{reservation_id}")
async def get_reservation(
    reservation_id: Annotated[UUID, Path(title="The ID of the reservation to get")],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)]
):
    """
       Get single reservation
    """
    # reservation = db.get(Reservation, reservation_id)
    query_filters = [Reservation.id == reservation_id]
    
    if current_user and current_user.user_type == "Customer":
        query_filters.append(Reservation.customer_id == current_user.id)

    reservation = db.exec(select(
        Reservation
    ).where(
        *query_filters
    )).first()
    
    if not reservation:
        raise HTTPException(status_code=404, detail="Reservation not found")

    if not current_user and reservation.owner_id:
        raise HTTPException(status_code=401, detail="Not permitted")
    
    resp_data = {
        **reservation.model_dump(),
        "park": reservation.park,
        "vehicle": reservation.vehicle,
        "created_by": reservation.created_by
    }
    return resp_data

def validate_park_user(user, db):
    pass

@router.get("/")
async def get_reservations(
    filter_query: Annotated[ReservationFilterParams, Query()],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)]
):
    """
       Get filtered reservations
    """
    limit = filter_query.limit
    offset = filter_query.offset
    if filter_query.page and not offset:
        offset = limit*(filter_query.page - 1)

    query_filters = []
    is_park_user = filter_query.park_id and validate_park_user(current_user, db)

    if filter_query.user_type == "Customer":
        if not current_user:
            return []
        query_filters.append(Reservation.customer_id == current_user.id)
    
    if is_park_user:
        query_filters.append(Reservation.park_id == filter_query.park_id)
        if filter_query.customer_id:
            query_filters.append(Reservation.customer_id == filter_query.customer_id)

    if filter_query.start_time:
        query_filters.append(Reservation.start_time >= now_datetime_tz(filter_query.start_time))
        
    if filter_query.end_time:
        query_filters.append(Reservation.start_time <= now_datetime_tz(filter_query.end_time))

    if filter_query.status:
        if(isinstance(filter_query.status, list)):
            query_filters.append(col(Reservation.status).in_(filter_query.status))
        else:
            query_filters.append(Reservation.status <= filter_query.status)
    
    statement = select(
        Reservation
    ).where(
        *query_filters
    ).offset(offset).limit(limit)
    reservations = db.exec(statement).all()

    resp_data = [{
        **reservation.model_dump(),
        "park": reservation.park,
        "vehicle": reservation.vehicle,
        "created_by": reservation.created_by
    } for reservation in reservations]
    return resp_data

def generate_access_code():
    """
    Security access code for park reservation
    """
    return ''.join(random.sample(['1','2','3','4','5','6','7','8','9','0'],6))

def get_overstay_fee(reservation, park):
    overstay_fee = 0
    duration_in_secs = (get_datetime(reservation.end_time) - get_datetime(reservation.start_time)).total_seconds()
    if reservation.in_time and reservation.out_time and park.overstay_penalty_rate:
        overstay_duration_secs = duration_in_secs - (get_datetime(reservation.out_time) - get_datetime(reservation.in_time)).total_seconds()
        has_penalty_fee = True
        if overstay_duration_secs > 0:
            grace_period_secs = 0
            if park.grace_period:
                grace_period_secs = park.grace_period*60
                if park.grace_period_unit_type == "Hours":
                    grace_period_secs = park.grace_period*60*60
                if overstay_duration_secs <= grace_period_secs:
                    has_penalty_fee = False
        else:
            has_penalty_fee = False

        if has_penalty_fee:
            overstay_duration = cint(overstay_duration_secs/60)
            if park.overstay_penalty_unit_type == "Hours":
                overstay_duration = cint(overstay_duration_secs/3600)
            overstay_fee = overstay_duration*park.overstay_penalty_rate
    return overstay_fee

@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_reservation(
    reservation: ReservationModel, 
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)]
):
    """
       Create new reservation
    """
    park = db.get(Park, reservation.park_id)
    duration_in_secs = (get_datetime(reservation.end_time) - get_datetime(reservation.start_time)).total_seconds()
    if duration_in_secs <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Start time must be earlier than end time",
        )
    duration = cint(duration_in_secs/60)
    if park.unit_type == "hour":
        duration = cint(duration_in_secs/3600)
    elif park.unit_type == "day":
        duration = cint(duration_in_secs/86400)
    amount = flt(duration*park.rate, 2)

    vehicle = None
    if reservation.vehicle:
        vehicle = Vehicle(
            license_number = reservation.vehicle.license_number.upper(),
            vehicle_model = reservation.vehicle.vehicle_model,
            vehicle_color = reservation.vehicle.vehicle_color,
            vehicle_type = reservation.vehicle.vehicle_type,
            user_id = None if not current_user else current_user.id,
            owner_id = None if not current_user else current_user.id,
            created_at=now_datetime_tz(),
            updated_at=now_datetime_tz()
        )
        db.add(vehicle)

    new_reservation = Reservation(
        customer_id = reservation.customer_id,
        start_time = now_datetime_tz(reservation.start_time),
        end_time = now_datetime_tz(reservation.end_time),
        in_time = reservation.in_time,
        out_time = reservation.out_time,
        rate = park.rate,
        unit_type = park.unit_type,
        amount = amount,
        amount_paid = reservation.amount_paid if reservation.check_in_method != "mobile_app" else 0,
        overstay_fee = get_overstay_fee(reservation, park),
        access_code = generate_access_code(), # None if reservation.status != "Pending" else generate_access_code(),
        status = reservation.status or "Pending",
        payment_status = reservation.payment_status or "Pending",
        payment_method = "Cash" if reservation.payment_status == "Paid" else None,
        check_in_method = reservation.check_in_method,
        vehicle_id = reservation.vehicle_id,
        vehicle = vehicle,
        park_id = reservation.park_id,
        owner_id = None if not current_user else current_user.id,
        created_at=now_datetime_tz(),
        updated_at=now_datetime_tz()
    )

    resp_data = {
        "park": park.model_dump(),
        "vehicle": vehicle.model_dump(),
    }
    
    db.add(new_reservation)
    db.commit()
    db.refresh(new_reservation)

    resp_data.update(**new_reservation.model_dump())
    return resp_data

@router.put("/{reservation_id}", status_code=status.HTTP_200_OK)
async def update_reservation(
    reservation_id: Annotated[UUID, Path(title="The ID of the reservation to update")],
    reservation: ReservationUpdateModel, 
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)]
) -> Reservation:
    """
        Update existing reservation
    """
    current_reservation = db.get(Reservation, reservation_id)
    if not current_reservation:
        raise HTTPException(status_code=404, detail="Reservation not found")

    park = db.get(Park, reservation.park_id)
    amount = current_reservation.amount
    if getdate(reservation.start_time) >= getdate():
        duration_in_secs = (get_datetime(reservation.end_time) - get_datetime(reservation.start_time)).total_seconds()
        duration = cint(duration_in_secs/60)
        if park.unit_type == "Hours":
            duration = cint(duration_in_secs/3600)
        amount = flt(duration*park.rate, 2)
    
    reservation_dict = reservation.model_dump(exclude_unset=True)
    for k, v in reservation_dict.items():
        if k == 'park_id':
            continue
        if k in ['start_time','end_time']:
            if current_reservation.status != "Pending":
                continue
        if k == "vehicle":
            vehicle = Vehicle(
                license_number = v.license_number,
                vehicle_model = v.vehicle.vehicle_model,
                vehicle_color = v.vehicle.vehicle_color,
                vehicle_type = v.vehicle_type,
                user_id = current_user.id,
                owner_id = current_user.id,
                created_at = now_datetime_tz(),
                updated_at = now_datetime_tz()
            )
            current_reservation.vehicle = vehicle
        current_reservation.sqlmodel_update({k: v})

    current_reservation.amount = amount
    if current_reservation.status != "Completed":
        current_reservation.overstay_fee = get_overstay_fee(reservation, park)
    current_reservation.updated_at = now_datetime_tz()
    current_reservation.modifier_id = current_user.id
    db.add(current_reservation)
    db.commit()
    db.refresh(current_reservation)
    return current_reservation

@router.delete("/{reservation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_reservation(
    reservation_id: Annotated[UUID, Path(title="The ID of the reservation to delete")],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)]
) -> None:
    """
        Delete existing reservation
    """
    current_reservation = db.get(Reservation, reservation_id)
    if not current_reservation:
        raise HTTPException(status_code=404, detail="Reservation not found")
    if current_reservation.status != "Pending":
        raise HTTPException(status_code=404, detail="Not allowed")
    if current_reservation.organization_id != current_user.organization_id:
        return
    db.delete(current_reservation)
    db.commit()
    return

@router.post("/review/{reservation_id}", status_code=status.HTTP_200_OK)
async def add_review(
    reservation_id: Annotated[UUID, Path(title="The ID of the reservation to update")],
    review: ReviewModel, 
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)]
) -> Reservation:
    """
        Update existing reservation
    """
    current_reservation = db.get(Reservation, reservation_id)
    if not current_reservation:
        raise HTTPException(status_code=404, detail="Reservation not found")

    user_review = db.exec(select(
        ParkReview
    ).where(
        ParkReview.reservation_id == current_reservation.id
    )).first()
    if user_review:
        user_review.rating = review.rating
        user_review.comment = review.comment
    else:
        user_review = ParkReview(
            rating = review.rating,
            comment = review.comment,
            reservation_id = current_reservation.id,
            park_id = current_reservation.park_id,
            owner_id = current_user.id,
            created_at=now_datetime_tz(),
            updated_at=now_datetime_tz()
        )
    
    db.add(user_review)
    db.commit()
    db.refresh(user_review)
    return user_review

@router.get("/verify-code")
async def verify_access_code(
    park_id: Annotated[UUID, Query()],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    access_code: Annotated[str | None, Query()] = None,
    license_number: Annotated[str | None, Query()] = None,
):
    """
       Get filtered reservations
    """
    if not (access_code or license_number):
        return

    query_filters = [
        Reservation.park_id == park_id,
        col(Reservation.status).in_(["Reserved","Parked"])
    ]
    if access_code:
        query_filters.append(
            Reservation.access_code == access_code
        )
    elif license_number:
        query_filters.append(
            Vehicle.license_number == license_number
        )
    statement = select(
        Reservation, Vehicle
    ).where(
        *query_filters
    )
    reservation = db.exec(statement).first()

    resp_data = {
        **reservation.model_dump(),
        "park": reservation.park,
        "vehicle": reservation.vehicle,
        "created_by": reservation.created_by
    }
    return resp_data