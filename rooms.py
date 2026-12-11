
from fastapi import APIRouter, Depends, HTTPException, Query, Path
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from sqlalchemy.dialects.postgresql import insert
from cache import get_cache, set_cache
from fastapi import Header
from idempotency import claim_key, save_response

from database import get_db
from models import Building, Room, Booking
from schemas import (
    BuildingResponse,
    RoomCreate,
    RoomResponse,
    UserResponse
)
from auth import get_current_user, require_admin

router = APIRouter(tags=["Rooms and Buildings"])



@router.get("/buildings", response_model=list[BuildingResponse])
def get_buildings(
    db: Session = Depends(get_db),
    user: UserResponse = Depends(get_current_user)
):
    cached_data = get_cache("campus:buildings")

    if cached_data is not None:
        return cached_data

    buildings = db.scalars(
        select(Building).order_by(Building.id)
    ).all()

    result = [
        BuildingResponse.model_validate(building).model_dump(mode="json")
        for building in buildings
    ]

    set_cache("campus:buildings", result, ttl=60)

    return result



@router.get("/rooms", response_model=list[RoomResponse])
def get_rooms(
    building_id: int | None = Query(None, gt=0, le=2147483647),
    min_capacity: int | None = Query(None, gt=0, le=10000),
    db: Session = Depends(get_db),
    user: UserResponse = Depends(get_current_user)
):
    query = select(Room).where(Room.is_active.is_(True))

    if building_id is not None:
        query = query.where(Room.building_id == building_id)

    if min_capacity is not None:
        query = query.where(Room.capacity >= min_capacity)

    return db.scalars(query.order_by(Room.id)).all()



@router.post(
    "/rooms",
    response_model=RoomResponse,
    status_code=201
)
def create_room(
    data: RoomCreate,
    idempotency_key: str = Header(
        ...,
        alias="Idempotency-Key",
        min_length=1,
        max_length=255
    ),
    db: Session = Depends(get_db),
    admin: UserResponse = Depends(require_admin)
):
    record_id, cached = claim_key(
        db,
        admin.id,
        idempotency_key,
        {
            "operation": "create_room",
            **data.model_dump()
        }
    )

    if cached is not None:
        return cached

    building = db.get(Building, data.building_id)

    if building is None:
        raise HTTPException(
            status_code=404,
            detail="Building not found"
        )

    statement = (
        insert(Room)
        .values(
            building_id=data.building_id,
            room_number=data.room_number,
            capacity=data.capacity,
            is_active=True
        )
        .on_conflict_do_nothing(
            index_elements=[
                Room.building_id,
                Room.room_number
            ]
        )
        .returning(Room)
    )

    room = db.scalar(statement)

    if room is None:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Room already exists"
        )

    response = RoomResponse.model_validate(
        room
    ).model_dump(mode="json")

    save_response(db, record_id, response, 201)

    db.commit()

    return response


@router.delete("/rooms/{room_id}")
def delete_room(
    room_id: int = Path(..., gt=0, le=2147483647),
    idempotency_key: str = Header(..., alias="Idempotency-Key", min_length=1, max_length=255),
    db: Session = Depends(get_db),
    admin: UserResponse = Depends(require_admin)
):
    record_id, cached = claim_key(db, admin.id, idempotency_key, {
        "operation": "deactivate_room", "room_id": room_id
    })
    if cached is not None:
        return cached

    room = db.scalar(
        select(Room)
        .where(Room.id == room_id)
        .with_for_update()
    )

    if room is None:
        raise HTTPException(
            status_code=404,
            detail="Room not found"
        )

    booking = db.scalar(
        select(Booking.id)
        .where(
            Booking.room_id == room_id,
            Booking.status == "confirmed",
            Booking.end_time > func.now()
        )
        .limit(1)
    )

    if booking is not None:
        raise HTTPException(
            status_code=409,
            detail="Room has active bookings"
        )

    room.is_active = False
    response = {"message": "Room deactivated"}
    save_response(db, record_id, response, 200)
    db.commit()
    return response
