
import pytest

from pydantic import ValidationError
from security import hash_password, verify_password
from security import create_access_token, decode_access_token
from schemas import BookingCreate


def test_password_hashing():
    password = "TestPassword123!"
    hashed = hash_password(password)

    assert hashed != password
    assert verify_password(password, hashed)
    assert not verify_password("wrongpassword", hashed)


def test_jwt_token():
    token = create_access_token(1)
    payload = decode_access_token(token)

    assert payload["sub"] == "1"
    assert "exp" in payload


def test_invalid_booking_time():
    with pytest.raises(ValidationError):
        BookingCreate(
            room_id=1,
            start_time="2027-01-15T12:00:00+05:00",
            end_time="2027-01-15T10:00:00+05:00"
        )


def test_invalid_room_id():
    with pytest.raises(ValidationError):
        BookingCreate(
            room_id=0,
            start_time="2027-01-15T10:00:00+05:00",
            end_time="2027-01-15T11:00:00+05:00"
        )

