
from datetime import datetime, timedelta, timezone
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

from fastapi.testclient import TestClient
from main import app


def register_and_login(client, email):
    password = "TestPassword123!"

    response = client.post(
        "/auth/register",
        headers={"Idempotency-Key": uuid4().hex},
        json={
            "full_name": "Test Student",
            "email": email,
            "password": password
        }
    )

    assert response.status_code == 201

    response = client.post(
        "/auth/login",
        data={
            "username": email,
            "password": password
        }
    )

    assert response.status_code == 200

    token = response.json()["access_token"]

    return {"Authorization": f"Bearer {token}"}


def booking_data():
    start = datetime.now(timezone.utc) + timedelta(days=2)
    end = start + timedelta(hours=1)

    return {
        "room_id": 1,
        "start_time": start.isoformat(),
        "end_time": end.isoformat()
    }


def test_health(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_database_connection(client):
    response = client.get("/db-check")

    assert response.status_code == 200
    assert response.json()["database"] == "connected"


def test_registration_and_login(client):
    headers = register_and_login(
        client, "student@example.com"
    )

    response = client.get(
        "/auth/me", headers=headers
    )

    assert response.status_code == 200
    assert response.json()["role"] == "user"


def test_unauthorized_access(client):
    response = client.get("/bookings")

    assert response.status_code == 401


def test_admin_access_denied(client):
    headers = register_and_login(
        client, "student@example.com"
    )

    response = client.get(
        "/admin/check", headers=headers
    )

    assert response.status_code == 403


def test_room_list(client):
    headers = register_and_login(
        client, "student@example.com"
    )

    response = client.get(
        "/rooms", headers=headers
    )

    assert response.status_code == 200
    assert len(response.json()) == 5


def test_idempotency(client):
    headers = register_and_login(
        client, "student@example.com"
    )

    headers["Idempotency-Key"] = "test-booking-1"
    data = booking_data()

    first = client.post(
        "/bookings", json=data, headers=headers
    )

    second = client.post(
        "/bookings", json=data, headers=headers
    )

    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json()["id"] == second.json()["id"]

    changed = client.post(
        "/bookings",
        json={**data, "room_id": 2},
        headers=headers
    )

    assert changed.status_code == 409

    bookings = client.get(
        "/bookings", headers=headers
    )

    assert len(bookings.json()) == 1


def test_double_booking(client):
    headers = register_and_login(
        client, "student@example.com"
    )

    data = booking_data()

    first = client.post(
        "/bookings",
        json=data,
        headers={
            **headers,
            "Idempotency-Key": "first"
        }
    )

    second = client.post(
        "/bookings",
        json=data,
        headers={
            **headers,
            "Idempotency-Key": "second"
        }
    )

    assert first.status_code == 201
    assert second.status_code == 409


def test_cancel_booking(client):
    headers = register_and_login(
        client, "student@example.com"
    )

    response = client.post(
        "/bookings",
        json=booking_data(),
        headers={
            **headers,
            "Idempotency-Key": "cancel-test"
        }
    )

    assert response.status_code == 201

    booking_id = response.json()["id"]

    response = client.patch(
        f"/bookings/{booking_id}/cancel",
        headers={**headers, "Idempotency-Key": "cancel-operation"}
    )

    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"


def test_concurrent_booking(client):
    first_user = register_and_login(
        client, "first@example.com"
    )

    second_user = register_and_login(
        client, "second@example.com"
    )

    data = booking_data()
    barrier = Barrier(2, timeout=10)

    def send_request(headers, key):
        with TestClient(app) as local_client:
            barrier.wait()

            response = local_client.post(
                "/bookings",
                json=data,
                headers={
                    **headers,
                    "Idempotency-Key": key
                }
            )

            return response.status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(
            send_request, first_user, "concurrent-1"
        )

        second = pool.submit(
            send_request, second_user, "concurrent-2"
        )

        results = [first.result(), second.result()]

    assert sorted(results) == [201, 409]

    first_bookings = client.get(
        "/bookings", headers=first_user
    )

    second_bookings = client.get(
        "/bookings", headers=second_user
    )

    assert len(first_bookings.json()) + len(
        second_bookings.json()
    ) == 1


def test_admin_room_management(client):
    from database import engine
    from sqlalchemy import text

    headers = register_and_login(
        client, "admin-test@example.com"
    )

    with engine.begin() as connection:
        connection.execute(text(
            "UPDATE users SET role_id = "
            "(SELECT id FROM roles WHERE name = 'admin') "
            "WHERE email = 'admin-test@example.com'"
        ))

    response = client.get("/admin/check", headers=headers)
    assert response.status_code == 200

    headers["Idempotency-Key"] = "admin-room-test"

    data = {
        "building_id": 1,
        "room_number": "999",
        "capacity": 50
    }

    first = client.post(
        "/rooms", json=data, headers=headers
    )

    assert first.status_code == 201

    second = client.post(
        "/rooms", json=data, headers=headers
    )

    assert second.status_code == 201
    assert first.json()["id"] == second.json()["id"]

    conflict = client.post(
        "/rooms",
        json={**data, "capacity": 60},
        headers=headers
    )

    assert conflict.status_code == 409

    room_id = first.json()["id"]

    deleted = client.delete(
        f"/rooms/{room_id}", headers={**headers, "Idempotency-Key": "deactivate-room"}
    )

    assert deleted.status_code == 200

    repeated = client.delete(
        f"/rooms/{room_id}", headers={**headers, "Idempotency-Key": "deactivate-room"}
    )

    assert repeated.status_code == 200

    rooms = client.get("/rooms", headers=headers)

    assert rooms.status_code == 200
    assert all(
        room["id"] != room_id for room in rooms.json()
    )


def test_available_rooms(client):
    headers = register_and_login(
        client, "available@example.com"
    )

    data = booking_data()

    params = {
        "start_time": data["start_time"],
        "end_time": data["end_time"]
    }

    response = client.get(
        "/rooms/available",
        params=params,
        headers=headers
    )

    assert response.status_code == 200
    assert len(response.json()) == 5

    booking = client.post(
        "/bookings",
        json=data,
        headers={
            **headers,
            "Idempotency-Key": "availability-test"
        }
    )

    assert booking.status_code == 201

    response = client.get(
        "/rooms/available",
        params=params,
        headers=headers
    )

    assert response.status_code == 200
    assert len(response.json()) == 4


def test_buildings(client):
    headers = register_and_login(
        client, "buildings@example.com"
    )

    response = client.get(
        "/buildings", headers=headers
    )

    assert response.status_code == 200
    assert len(response.json()) == 2


def test_duplicate_registration(client):
    data = {
        "full_name": "Test Student",
        "email": "duplicate@example.com",
        "password": "TestPassword123!"
    }

    first = client.post("/auth/register", json=data, headers={"Idempotency-Key": uuid4().hex})
    second = client.post("/auth/register", json=data, headers={"Idempotency-Key": uuid4().hex})

    assert first.status_code == 201
    assert second.status_code == 409



def test_registration_retry(client):
    data = {"full_name": "Retry Student", "email": "retry@example.com", "password": "TestPassword123!"}
    headers = {"Idempotency-Key": "register-retry"}
    first = client.post("/auth/register", json=data, headers=headers)
    repeated = client.post("/auth/register", json=data, headers=headers)
    assert first.status_code == repeated.status_code == 201
    assert first.json() == repeated.json()
    for changed in ({**data, "password": "DifferentPassword123!"}, {**data, "full_name": "Changed Student"}):
        assert client.post("/auth/register", json=changed, headers=headers).status_code == 409
    assert client.post("/auth/register", json=data).status_code == 422


def test_cancel_retry_and_audit(client):
    from database import engine
    from sqlalchemy import text
    auth = register_and_login(client, "cancel-retry@example.com")
    create_headers = {**auth, "Idempotency-Key": "create-before-cancel"}
    first = client.post("/bookings", json=booking_data(), headers=create_headers)
    assert first.status_code == 201
    booking_id = first.json()["id"]
    url = f"/bookings/{booking_id}/cancel"
    assert client.patch(url, headers=auth).status_code == 422
    assert client.patch(url, headers=create_headers).status_code == 409
    headers = {**auth, "Idempotency-Key": "cancel-retry"}
    cancelled = client.patch(url, headers=headers)
    assert cancelled.status_code == 200
    assert client.patch(url, headers=headers).json() == cancelled.json()
    assert client.patch(url, headers={**auth, "Idempotency-Key": "cancel-new"}).status_code == 200
    assert client.patch(f"/bookings/{booking_id + 1}/cancel", headers=headers).status_code == 409
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT count(*) FROM audit_logs WHERE action = 'booking_cancelled'")) == 1


def test_deactivate_retry(client):
    from database import engine
    from sqlalchemy import text
    auth = register_and_login(client, "deactivate@example.com")
    with engine.begin() as connection:
        connection.execute(text("UPDATE users SET role_id = (SELECT id FROM roles WHERE name = 'admin') WHERE email = 'deactivate@example.com'"))
    assert client.delete("/rooms/1", headers=auth).status_code == 422
    headers = {**auth, "Idempotency-Key": "deactivate-retry"}
    first = client.delete("/rooms/1", headers=headers)
    assert first.status_code == 200
    repeated = client.delete("/rooms/1", headers=headers)
    assert repeated.status_code == 200 and repeated.json() == first.json()
    assert client.delete("/rooms/2", headers=headers).status_code == 409
    assert client.delete("/rooms/1", headers={**auth, "Idempotency-Key": "deactivate-new"}).status_code == 200
    assert {room["id"] for room in client.get("/rooms", headers=auth).json()} == {2, 3, 4, 5}
