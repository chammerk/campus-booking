
from datetime import datetime, timedelta, timezone
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from fastapi.testclient import TestClient
from main import app


def register_and_login(client, email):
    password = "TestPassword123!"

    response = client.post(
        "/auth/register",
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
        headers=headers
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
