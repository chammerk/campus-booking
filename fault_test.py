
import subprocess
import httpx

from datetime import datetime, timedelta, timezone
from uuid import uuid4

BASE_URL = "http://127.0.0.1:8000"


def docker(*args):
    subprocess.run(["docker", "compose", *args], check=True)


def run_fault_test():
    email = f"fault-{uuid4().hex}@example.com"
    password = uuid4().hex

    with httpx.Client(base_url=BASE_URL, timeout=15) as client:

        response = client.post("/auth/register", headers={"Idempotency-Key": uuid4().hex}, json={
            "full_name": "Fault Test User",
            "email": email,
            "password": password
        })
        assert response.status_code == 201

        response = client.post("/auth/login", data={
            "username": email,
            "password": password
        })
        assert response.status_code == 200

        client.headers.update({
            "Authorization": f"Bearer {response.json()['access_token']}"
        })

        start = datetime.now(timezone.utc) + timedelta(days=30)
        end = start + timedelta(hours=1)

        response = client.get("/rooms/available", params={
            "start_time": start.isoformat(),
            "end_time": end.isoformat()
        })
        assert response.status_code == 200
        assert response.json(), "No available rooms"

        data = {
            "room_id": response.json()[0]["id"],
            "start_time": start.isoformat(),
            "end_time": end.isoformat()
        }

        headers = {"Idempotency-Key": uuid4().hex}

        first = client.post(
            "/bookings", json=data, headers=headers
        )
        assert first.status_code == 201

        booking_id = first.json()["id"]
        print("PASS: Initial booking created")

        try:
            docker("stop", "backend1")

            response = client.get("/health")
            assert response.status_code == 200
            assert response.json()["instance"] == "backend-2"
            print("PASS: Backend failover")

            retry = client.post(
                "/bookings", json=data, headers=headers
            )

            assert retry.status_code == 201
            assert retry.json()["id"] == booking_id
            print("PASS: Idempotency after backend failure")

            response = client.get("/bookings")
            assert response.status_code == 200
            assert len(response.json()) == 1
            print("PASS: Data consistency preserved")

            docker("stop", "redis")

            response = client.get("/buildings")
            assert response.status_code == 200
            assert len(response.json()) > 0
            print("PASS: Redis failure fallback")

            response = client.patch(
                f"/bookings/{booking_id}/cancel", headers={"Idempotency-Key": uuid4().hex}
            )
            assert response.status_code == 200
            assert response.json()["status"] == "cancelled"
            print("PASS: Booking cancellation during failure")

        finally:
            docker("start", "redis", "backend1")

    print("\nALL FAULT TESTS PASSED")


if __name__ == "__main__":
    run_fault_test()
