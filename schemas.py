
from typing import Annotated
from pydantic import BaseModel, EmailStr, Field, StringConstraints


class UserRegister(BaseModel):
    full_name: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True,
            min_length=2,
            max_length=150
        )
    ]
    email: EmailStr = Field(max_length=150)
    password: str = Field(min_length=8, max_length=128)


class UserResponse(BaseModel):
    id: int
    full_name: str
    email: str
    role: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"



from pydantic import ConfigDict


class BuildingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    address: str


class RoomCreate(BaseModel):
    building_id: int = Field(gt=0, le=2147483647)
    room_number: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True,
            min_length=1,
            max_length=20
        )
    ]
    capacity: int = Field(gt=0, le=10000)


class RoomResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    building_id: int
    room_number: str
    capacity: int
    is_active: bool


from datetime import datetime
from pydantic import AwareDatetime, model_validator


class BookingCreate(BaseModel):
    room_id: int = Field(gt=0, le=2147483647)
    start_time: AwareDatetime
    end_time: AwareDatetime

    @model_validator(mode="after")
    def validate_time(self):
        if self.end_time <= self.start_time:
            raise ValueError("End time must be after start time")
        return self


class BookingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    room_id: int
    start_time: datetime
    end_time: datetime
    status: str
