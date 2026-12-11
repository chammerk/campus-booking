
import os
import secrets
import pytest

os.environ["DATABASE_URL"] = (
    "postgresql+psycopg://campus_user:"
    "campus_password@localhost:5433/campus_booking_test"
)

os.environ["JWT_SECRET"] = secrets.token_urlsafe(48)
os.environ["REDIS_URL"] = ""

from fastapi.testclient import TestClient
from sqlalchemy import text

from database import engine
from main import app
from seed import seed_database


@pytest.fixture
def client():
    assert engine.url.database == "campus_booking_test"

    with engine.begin() as connection:
        connection.execute(text(
            "TRUNCATE TABLE audit_logs, idempotency_keys, "
            "bookings, rooms, buildings, users, roles "
            "RESTART IDENTITY CASCADE"
        ))

    seed_database()

    with TestClient(app) as test_client:
        yield test_client

