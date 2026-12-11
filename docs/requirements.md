
# System Requirements

## 1. Problem Statement

Universities need a reliable system for managing
classroom reservations. Manual booking can cause
schedule conflicts, duplicate reservations, and
inefficient resource allocation.

The Campus Room Booking System solves these problems
using a distributed backend architecture.

## 2. Functional Requirements

| ID | Requirement |
|---|---|
| FR01 | Users can register an account. |
| FR02 | Users can authenticate using JWT tokens. |
| FR03 | Users can view university buildings. |
| FR04 | Users can filter rooms by capacity and building. |
| FR05 | Users can search for available rooms. |
| FR06 | Users can create reservations. |
| FR07 | Users can view their booking history. |
| FR08 | Users can cancel their reservations. |
| FR09 | Administrators can create rooms. |
| FR10 | Administrators can deactivate rooms. |
| FR11 | The system prevents overlapping reservations. |
| FR12 | Repeated creation requests support idempotency keys. |

## 3. Non-Functional Requirements

| ID | Requirement | Target |
|---|---|---|
| NFR01 | Health endpoint latency | P95 below 100 ms during normal operation |
| NFR02 | Health endpoint throughput | At least 100 requests per second |
| NFR03 | Backend fault tolerance | No failed requests in a 100-request failover test |
| NFR04 | Data consistency | Zero duplicate reservations in the concurrency test |
| NFR05 | Code coverage | At least 80% across measured application modules |
| NFR06 | Deployment | Startup using one Docker Compose command |
| NFR07 | Authentication | JWT expiration after 60 minutes |
| NFR08 | Cache lifetime | 60 seconds |

## 4. Capacity Estimation

The following values are design assumptions for
a medium-sized university, not measured production data.

- Registered users: 5,000
- Daily active users: 1,000
- Concurrent users: 100
- University buildings: 5
- Available rooms: 100
- Daily bookings: 500
- Annual bookings: 182,500
- Estimated peak workload: 50 requests per second
- Estimated booking record size: 1 KB
- Annual raw booking storage: approximately 183 MB
- Planned database storage: 5 GB

Additional storage is reserved for indexes,
audit logs, idempotency records, and database overhead.

## 5. CAP Theorem

The booking subsystem prioritizes consistency over
availability when access to the authoritative
PostgreSQL database is interrupted.

Database transactions and row-level locks prevent
overlapping reservations.

If a backend cannot access PostgreSQL, it cannot
safely accept a booking.

The design therefore follows a CP-oriented policy
for critical booking operations.

However, PostgreSQL is not replicated in the
current implementation, so full distributed
database partition tolerance is not demonstrated.

## 6. PACELC

During database communication failures, booking
consistency is prioritized over availability.

During normal operation, booking transactions
prioritize consistency over minimum latency.

Building information uses Redis caching to reduce
latency, accepting temporary staleness of up to
60 seconds.

## 7. Verification Results

- Automated tests: 20 passed, 0 failed
- Statement coverage: 92% across eight modules
- Fault injection checks: 6 passed
- Normal health throughput: 436.55 RPS
- Normal P95 latency: 36.96 ms
- Failover health throughput: 44.89 RPS
- Failover P95 latency: 2021.88 ms
- Failed benchmark requests: 0
- Clean clone startup: Passed on the development host

## 8. Limitations

- PostgreSQL remains a single point of failure.
- Nginx is not replicated.
- All containers run on one physical host.
- Performance results measure the health endpoint,
  not the maximum booking transaction throughput.
- Explicit idempotency keys are implemented for
  room creation and booking creation.
- Production deployment requires stronger
  credential management and TLS.
