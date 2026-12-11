
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Path
from idempotency import claim_key, save_response
from pydantic import AwareDatetime
from sqlalchemy import select
from sqlalchemy.orm import Session

import hashlib
import json

from fastapi import Header
from sqlalchemy.dialects.postgresql import insert
from models import IdempotencyKey

from database import get_db
from models import Room, Booking, AuditLog
from schemas import (
    BookingCreate,
    BookingResponse,
    RoomResponse,
    UserResponse
)
from auth import get_current_user

router = APIRouter(tags=["Bookings"])


@router.get(
    "/rooms/available",
    response_model=list[RoomResponse]
)
def available_rooms(
    start_time: AwareDatetime,
    end_time: AwareDatetime,
    db: Session = Depends(get_db),
    user: UserResponse = Depends(get_current_user)
):
    if end_time <= start_time:
        raise HTTPException(
            status_code=400,
            detail="Invalid time range"
        )

    conflict = select(Booking.id).where(
        Booking.room_id == Room.id,
        Booking.status == "confirmed",
        Booking.start_time < end_time,
        Booking.end_time > start_time
    ).exists()

    return db.scalars(
        select(Room)
        .where(
            Room.is_active.is_(True),
            ~conflict
        )
        .order_by(Room.id)
    ).all()



@router.post(
    "/bookings",
    response_model=BookingResponse,
    status_code=201
)
def create_booking(
    data: BookingCreate,
    idempotency_key: str = Header(
        ...,
        alias="Idempotency-Key",
        min_length=1,
        max_length=255
    ),
    db: Session = Depends(get_db),
    user: UserResponse = Depends(get_current_user)
):
    request_data = {
        "operation": "create_booking",
        "room_id": data.room_id,
        "start_time": data.start_time.astimezone(
            timezone.utc
        ).isoformat(),
        "end_time": data.end_time.astimezone(
            timezone.utc
        ).isoformat()
    }

    request_hash = hashlib.sha256(
        json.dumps(
            request_data,
            sort_keys=True
        ).encode()
    ).hexdigest()

    statement = (
        insert(IdempotencyKey)
        .values(
            user_id=user.id,
            key=idempotency_key,
            request_hash=request_hash
        )
        .on_conflict_do_nothing(
            index_elements=[
                IdempotencyKey.user_id,
                IdempotencyKey.key
            ]
        )
        .returning(IdempotencyKey.id)
    )

    record_id = db.scalar(statement)

    if record_id is None:
        existing = db.scalar(
            select(IdempotencyKey).where(
                IdempotencyKey.user_id == user.id,
                IdempotencyKey.key == idempotency_key
            )
        )

        if existing.request_hash != request_hash:
            raise HTTPException(
                status_code=409,
                detail="Idempotency key already used for a different request"
            )

        return existing.response

    if data.start_time <= datetime.now(timezone.utc):
        raise HTTPException(
            status_code=400,
            detail="Booking must be in the future"
        )

    room = db.scalar(
        select(Room)
        .where(Room.id == data.room_id)
        .with_for_update()
    )

    if room is None or not room.is_active:
        raise HTTPException(
            status_code=404,
            detail="Room not available"
        )

    conflict = db.scalar(
        select(Booking.id)
        .where(
            Booking.room_id == data.room_id,
            Booking.status == "confirmed",
            Booking.start_time < data.end_time,
            Booking.end_time > data.start_time
        )
        .limit(1)
    )

    if conflict is not None:
        raise HTTPException(
            status_code=409,
            detail="Room is already booked"
        )

    booking = Booking(
        user_id=user.id,
        room_id=data.room_id,
        start_time=data.start_time,
        end_time=data.end_time,
        status="confirmed"
    )

    db.add(booking)
    db.flush()

    response = BookingResponse.model_validate(
        booking
    ).model_dump(mode="json")

    record = db.get(IdempotencyKey, record_id)
    record.response = response
    record.status_code = 201

    db.add(AuditLog(
        user_id=user.id,
        action="booking_created",
        details=f"Booking ID: {booking.id}"
    ))

    db.commit()

    return response



@router.get(
    "/bookings",
    response_model=list[BookingResponse]
)
def get_bookings(
    db: Session = Depends(get_db),
    user: UserResponse = Depends(get_current_user)
):
    return db.scalars(
        select(Booking)
        .where(Booking.user_id == user.id)
        .order_by(Booking.start_time)
    ).all()


@router.patch(
    "/bookings/{booking_id}/cancel",
    response_model=BookingResponse
)
def cancel_booking(
    booking_id: int = Path(..., gt=0, le=2147483647),
    idempotency_key: str = Header(..., alias="Idempotency-Key", min_length=1, max_length=255),
    db: Session = Depends(get_db),
    user: UserResponse = Depends(get_current_user)
):
    record_id, cached = claim_key(db, user.id, idempotency_key, {
        "operation": "cancel_booking", "booking_id": booking_id
    })
    if cached is not None:
        return cached

    room_id = db.scalar(
        select(Booking.room_id).where(
            Booking.id == booking_id,
            Booking.user_id == user.id
        )
    )

    if room_id is None:
        raise HTTPException(
            status_code=404,
            detail="Booking not found"
        )

    db.scalar(
        select(Room)
        .where(Room.id == room_id)
        .with_for_update()
    )

    booking = db.scalar(
        select(Booking)
        .where(
            Booking.id == booking_id,
            Booking.user_id == user.id
        )
        .with_for_update()
    )

    if booking.status == "cancelled":
        response = BookingResponse.model_validate(booking).model_dump(mode="json")
        save_response(db, record_id, response, 200)
        db.commit()
        return response

    if booking.start_time <= datetime.now(timezone.utc):
        raise HTTPException(
            status_code=400,
            detail="Booking has already started"
        )

    booking.status = "cancelled"

    db.add(AuditLog(
        user_id=user.id,
        action="booking_cancelled",
        details=f"Booking ID: {booking.id}"
    ))

    response = BookingResponse.model_validate(booking).model_dump(mode="json")
    save_response(db, record_id, response, 200)
    db.commit()
    return response
