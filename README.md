
# Campus Room Booking System

## CSS4004 — Distributed Systems Final Project

### Project Overview

Campus Room Booking System is a distributed backend
service designed to manage university classrooms
and room reservations.

The system prevents overlapping bookings, provides
secure authentication, supports role-based access
control, and maintains service availability during
individual backend failures.

## Technology Stack

- Python 3.14
- FastAPI
- PostgreSQL 16
- SQLAlchemy
- Alembic
- Redis 7
- Nginx
- Docker and Docker Compose
- JWT Authentication
- Argon2 Password Hashing
- Pytest
- Git and GitHub

## Main Features

- User registration and authentication
- Role-based access control
- Building and room management
- Room availability search
- Room reservation and cancellation
- Booking history
- Idempotency keys for all five persistent write endpoints
- Concurrent booking protection
- Load balancing
- Backend failover
- Redis caching with database fallback
- Automated database migrations

## System Architecture

The system contains two FastAPI backend replicas,
an Nginx load balancer, a PostgreSQL database,
and a shared Redis cache.

PostgreSQL acts as the authoritative data source.
Redis caches building information for 60 seconds.

Database transactions and row-level locking prevent
conflicting room reservations.

## Installation and Startup

Requirements:

- Docker Desktop
- Docker Compose
- Git

Clone the repository:

    git clone https://github.com/chammerk/campus-booking.git
    cd campus-booking

Start the system:

    docker compose up -d --build

Database migrations, seed data, and the shared JWT
secret are initialized automatically.

## API Documentation

Swagger UI:

    http://127.0.0.1:8000/docs

OpenAPI specification:

    http://127.0.0.1:8000/openapi.json

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | / | API information |
| GET | /health | Health check |
| GET | /db-check | Database connection |
| POST | /auth/register | Register user |
| POST | /auth/login | Authenticate user |
| GET | /auth/me | User profile |
| GET | /admin/check | Admin access check |
| GET | /buildings | List buildings |
| GET | /rooms | List rooms |
| POST | /rooms | Create room |
| DELETE | /rooms/{room_id} | Deactivate room |
| GET | /rooms/available | Find available rooms |
| POST | /bookings | Create booking |
| GET | /bookings | Booking history |
| PATCH | /bookings/{booking_id}/cancel | Cancel booking |

## Database

The database contains seven application tables:

- roles
- users
- buildings
- rooms
- bookings
- idempotency_keys
- audit_logs

Alembic also maintains the alembic_version table.

## Baseline Testing Results (before final idempotency update)

- Total automated tests: 20
- Passed tests: 20
- Failed tests: 0
- Code coverage: 92% across eight measured modules
- Test execution time: 8.50 seconds
- Fault injection checks: 6 out of 6 passed
- Clean clone startup: Passed

## Performance Benchmark

The benchmark used the /health endpoint with
100 requests and 10 concurrent workers.

| Metric | Two Backends | Backend Failure |
|---|---:|---:|
| Successful requests | 100 | 100 |
| Failed requests | 0 | 0 |
| Requests per second | 1121.65 | 48.11 |
| Average latency (ms) | 8.37 | 207.37 |
| P95 latency (ms) | 15.21 | 2006.58 |

These measurements represent health endpoint
performance, not the full booking workload.

## Fault Tolerance

When one backend becomes unavailable, Nginx
redirects requests to the remaining backend.

If Redis becomes unavailable, the application
retrieves building information from PostgreSQL.

Successful booking responses are stored with
idempotency keys in PostgreSQL, allowing safe
retries after backend failures.

## Current Limitations

- PostgreSQL is a single point of failure.
- Nginx is not replicated.
- Deployment runs on a single Docker host.
- Administrator provisioning requires a separate
  setup step.
- Local database credentials are for development
  and demonstration only.

## AI Use Statement

Generative AI was used to assist with architecture
planning, code scaffolding, debugging, test design,
and documentation.

The implementation was executed and tested locally.
Reported test results and benchmark measurements
were obtained from actual project executions.

## Course Information

Course: CSS4004 — Distributed Systems

Project: Distributed Campus Room Booking System

Academic Year: 2026–2027



## Technical Documentation

- [System Requirements](docs/requirements.md)
- [High-Level Design](docs/HLD.md)
- [Low-Level Design](docs/LLD.md)
- [Entity-Relationship Diagram](docs/ERD.md)


## Idempotency Contract

All persistent write endpoints require an `Idempotency-Key` header:
registration, room creation, room deactivation, booking creation and
booking cancellation. Use a fresh random UUID per logical operation;
retry with the same key and the same input. Keys are scoped to a user
(registration resolves the user through the normalized email). A matching
successful request returns the original response; a conflicting use returns
409. Registration replay additionally requires the original password;
only an Argon2 password hash is stored. Failed transactions do not reserve
keys. Login issues a token but does not mutate persistent domain state.

## Reproducing Tests (Windows PowerShell)

Start Docker Desktop and run the system. In a Python 3.14 virtual environment,
install dependencies using `python -m pip install -r requirements.txt`.
Create a separate test database once (skip if it exists):

```powershell
 docker compose exec postgres createdb -U campus_user campus_booking_test
 $env:DATABASE_URL = "postgresql+psycopg://campus_user:campus_password@localhost:5433/campus_booking_test"
 python -m alembic upgrade head
 Remove-Item Env:DATABASE_URL
 python -m pytest tests -v --cov=main --cov=auth --cov=bookings --cov=rooms --cov=security --cov=schemas --cov=cache --cov=idempotency --cov-report=term-missing
```

The fixture truncates only the dedicated test database. Do not point it at
production. The baseline logs in `evidence/` predate the final idempotency
update; rerun the tests before claiming updated results.

For a local demo administrator, register a user via Swagger with a fresh
idempotency key, then execute the following (replace the example email):

```powershell
 docker compose exec postgres psql -U campus_user -d campus_booking -c "UPDATE users SET role_id = (SELECT id FROM roles WHERE name = 'admin') WHERE email = 'admin@example.com';"
```

Run `python fault_test.py` on the local running stack to exercise failover;
run `python benchmark.py` to measure the health endpoint. Fault injection
briefly stops backend1 and Redis; use a development environment only.
