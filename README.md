# ClassQueue

ClassQueue is a REST API for booking places in group training sessions.

Each training session has a fixed capacity. When a session is full, new
bookings join a first-in, first-out (FIFO) waiting list. Cancelling a
confirmed booking automatically promotes the first eligible person in
the queue.

The application handles concurrent booking requests, prevents duplicate
active bookings, and preserves booking history.

## Features

- User registration and authentication.
- JWT access tokens and rotating refresh tokens.
- Refresh token reuse detection and session family revocation.
- Training session creation and browsing.
- Capacity-aware booking.
- Automatic FIFO waitlist management.
- Idempotent booking cancellation.
- Personal booking history.
- PostgreSQL transactions and row-level locking.
- Structured JSON logging with correlation IDs.
- Liveness and readiness endpoints.
- Automated testing and continuous integration.

## Technology stack

| Area | Technology |
|---|---|
| Language | Python 3.14 |
| Web framework | FastAPI |
| Validation | Pydantic v2 |
| Database | PostgreSQL 16 |
| ORM | SQLAlchemy 2.x async |
| Database driver | asyncpg |
| Migrations | Alembic |
| Authentication | JWT and rotating refresh tokens |
| Logging | structlog |
| Testing | pytest, pytest-asyncio, HTTPX, pytest-cov |
| Static analysis | Ruff, mypy |
| Dependency management | uv |
| Containerization | Docker and Docker Compose |
| CI | GitHub Actions |

## Quick start

### Prerequisites

- Docker with Docker Compose v2.
- Available local ports `8002` and `55432`.

### Start the application

From the root of a fresh checkout, run:

```bash
docker compose up --build -d --wait
```

Docker Compose starts PostgreSQL, applies Alembic migrations, and starts
the API.

The default local Compose configuration generates a JWT signing secret
when one is not supplied. The secret is stored in a named Docker volume.

No local Python installation or manually created `.env` file is required
for the default Compose setup.

### Verify the application

```bash
docker compose ps -a
```

Check the health endpoints:

```bash
curl -i http://localhost:8002/health/live
```

```bash
curl -i http://localhost:8002/health/ready
```

Both endpoints should return HTTP `200` when the application and
database are available.

| Resource | URL |
|---|---|
| Swagger UI | http://localhost:8002/docs |
| ReDoc | http://localhost:8002/redoc |
| OpenAPI schema | http://localhost:8002/openapi.json |
| Liveness | http://localhost:8002/health/live |
| Readiness | http://localhost:8002/health/ready |

### Stop the application

```bash
docker compose down
```

Named volumes retain the development database and generated signing
secret between container restarts.

The default Compose configuration is intended for local development
and evaluation.

## Booking workflow

A booking has one of three states.

| Status | Meaning |
|---|---|
| `confirmed` | The user has a reserved place. |
| `waitlisted` | The user is waiting for an available place. |
| `cancelled` | The booking is inactive and retained for history. |

```mermaid
stateDiagram-v2
    [*] --> confirmed: Place available
    [*] --> waitlisted: Session full
    waitlisted --> confirmed: First in queue when a place opens
    confirmed --> cancelled: Owner cancels
    waitlisted --> cancelled: Owner cancels
    cancelled --> [*]
```

### Business rules

- A training session must have a positive capacity and a future start time.
- A user can have at most one active booking per training session.
- A duplicate active booking returns HTTP `409`.
- Booking and active cancellation are allowed before the session starts.
- Cancelling a confirmed booking promotes the oldest active waitlisted
  booking, if one exists.
- Cancelling a waitlisted booking does not promote another user.
- Repeating a successful cancellation does not trigger another promotion.
- A user can book again after cancellation.
- A new booking joins the back of the queue when the session is full.

### Example

Consider a training session with a capacity of one.

| Action | Alice | Bob | Carol |
|---|---|---|---|
| Alice books | Confirmed | — | — |
| Bob books | Confirmed | Waitlisted | — |
| Carol books | Confirmed | Waitlisted | Waitlisted |
| Alice cancels | Cancelled | Confirmed | Waitlisted |
| Alice books again | Waitlisted | Confirmed | Waitlisted |
| Bob cancels | Waitlisted | Cancelled | Confirmed |

Carol receives the next available place because she joined the queue
before Alice's new booking.

## Architecture

ClassQueue uses a layered architecture with explicit dependencies and
separate responsibilities for HTTP handling, business logic, and
persistence.

```mermaid
flowchart TD
    Client[HTTP client] --> API[FastAPI routes]
    API --> Schemas[Pydantic schemas]
    API --> Services[Application services]
    Services --> Domain[Domain entities and rules]
    Services --> Contracts[Repository protocols]
    SQL[SQLAlchemy repositories] -. implements .-> Contracts
    SQL --> Database[(PostgreSQL)]
    Bootstrap[Application bootstrap] --> Services
    Bootstrap --> SQL
```

### Project structure

| Path | Responsibility |
|---|---|
| `src/classqueue/main.py` | Application factory and lifespan |
| `src/classqueue/bootstrap.py` | Dependency construction |
| `src/classqueue/api/` | HTTP routes, dependencies and request handling |
| `src/classqueue/schemas/` | Request and response validation |
| `src/classqueue/services/` | Business workflows and transaction boundaries |
| `src/classqueue/domain/` | Entities, business rules, errors and repository contracts |
| `src/classqueue/repositories/` | SQLAlchemy persistence implementations |
| `src/classqueue/db/` | ORM models and database session management |
| `src/classqueue/security/` | Password hashing and token handling |
| `src/classqueue/core/` | Configuration and logging |
| `migrations/` | Alembic migrations |
| `tests/` | Unit, integration and API tests |
| `scripts/` | Development and verification utilities |
| `docs/` | Design notes and SQL examples |

The application factory creates the FastAPI application and registers
its routes and exception handlers.

The application lifespan initializes database resources and the
dependency container, then disposes of the database engine during
shutdown.

Services depend on repository contracts. SQLAlchemy repositories
implement these contracts and encapsulate database operations.

See the [design note](docs/design.md) for the original domain rules,
architecture, and deployment plan.

## Database design

The application uses four main entities.

```mermaid
erDiagram
    USERS ||--o{ REFRESH_SESSIONS : owns
    USERS ||--o{ TRAINING_SESSIONS : creates
    USERS ||--o{ BOOKINGS : makes
    TRAINING_SESSIONS ||--o{ BOOKINGS : contains

    USERS {
        uuid id PK
        string email UK
        string password_hash
    }

    REFRESH_SESSIONS {
        uuid id PK
        uuid user_id FK
        uuid family_id
        string token_digest UK
        datetime expires_at
        datetime revoked_at
    }

    TRAINING_SESSIONS {
        uuid id PK
        uuid creator_id FK
        string title
        datetime starts_at
        int capacity
    }

    BOOKINGS {
        int id PK
        uuid user_id FK
        uuid training_session_id FK
        string status
        datetime created_at
    }
```

### Database constraints

The database enforces several important invariants.

- User email addresses are unique.
- Training session capacity must be positive.
- Booking status must be one of the supported values.
- Foreign keys preserve relationships between entities.
- A partial unique index prevents duplicate active bookings.

The active booking index covers confirmed and waitlisted rows.
Cancelled rows remain available for historical queries.

This allows a user to create a new booking after cancellation while
preserving previous booking records.

## Concurrency and consistency

### Preventing overbooking

Checking the number of confirmed bookings without coordinating
concurrent requests can allow multiple users to claim the same
remaining place.

ClassQueue uses a PostgreSQL row-level lock on the training session.

The booking workflow performs the following operations inside a
transaction:

1. Acquire the training session row using `SELECT FOR UPDATE`.
2. Check whether booking is still allowed.
3. Check for an existing active booking.
4. Count confirmed bookings.
5. Determine the initial booking status.
6. Insert the booking.
7. Commit the transaction and release the lock.

Concurrent booking and cancellation requests for the same training
session acquire the same lock.

Operations on different training sessions can proceed independently.

### Maintaining FIFO order

Booking IDs are assigned after acquiring the training session lock.

The next eligible waitlisted booking is selected in ascending booking
ID order.

Queue order therefore follows admission to the booking transaction.
Concurrent HTTP requests may acquire the lock in a different order
from their arrival at the server.

### Atomic cancellation and promotion

Cancelling a confirmed booking and promoting the next waitlisted
booking happen in the same transaction.

If either operation fails, the transaction rolls back.

Repeated cancellation requests return the existing cancelled booking
without promoting another person.

The SQL used to inspect waitlist selection is available in
[docs/sql/next_waitlisted.sql](docs/sql/next_waitlisted.sql).

## Authentication

ClassQueue supports JWT access tokens and rotating refresh tokens.

1. Register an account.
2. Log in with an email address and password.
3. Send the access token as a Bearer token.
4. Exchange a valid refresh token for a new token pair.
5. Log out to revoke the refresh token family.

Authenticated requests use the following header:

```http
Authorization: Bearer <access_token>
```

Refresh tokens are stored as digests in PostgreSQL.

Each successful refresh consumes the current refresh token and creates
a replacement. Reuse of a consumed, unexpired refresh token triggers
revocation of the corresponding token family.

Existing access tokens remain subject to their own expiration rules.

## API reference

Business endpoints use the `/api/v1` prefix.

### Authentication and users

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/v1/auth/register` | Register a user |
| POST | `/api/v1/auth/login` | Obtain a token pair |
| POST | `/api/v1/auth/refresh` | Rotate a refresh token |
| POST | `/api/v1/auth/logout` | Revoke a refresh token family |
| GET | `/api/v1/users/me` | Get the current user |

### Training sessions and bookings

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/v1/training-sessions` | Create a training session |
| GET | `/api/v1/training-sessions` | List upcoming training sessions |
| POST | `/api/v1/training-sessions/{session_id}/bookings` | Book a place |
| DELETE | `/api/v1/training-sessions/{session_id}/bookings/{booking_id}` | Cancel an owned booking |
| GET | `/api/v1/bookings/me` | List personal bookings |

### Health checks

| Method | Endpoint | Description |
|---|---|---|
| GET | `/health/live` | Check application liveness |
| GET | `/health/ready` | Check database availability |

### Common HTTP responses

| Status | Meaning |
|---|---|
| `200` | Successful request |
| `201` | Resource created |
| `401` | Missing or invalid authentication |
| `404` | Resource unavailable to the current user |
| `409` | Resource conflict |
| `422` | Invalid request or business rule violation |
| `503` | Application dependency unavailable |

Example validation error:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Request validation failed."
  }
}
```

The complete API schema is available through Swagger UI at `/docs`.

## API example

The following example uses Bash or Zsh, curl, and Python 3.

Start the Compose application first and run the commands in the same
terminal session.

### 1. Prepare a unique account

```bash
BASE_URL="http://localhost:8002/api/v1"
EMAIL="member-$(python3 -c 'import uuid; print(uuid.uuid4().hex)')@example.com"
PASSWORD="training-pass-2026"

CREDENTIALS=$(printf '{"email":"%s","password":"%s"}' "$EMAIL" "$PASSWORD")
```

### 2. Register

```bash
curl -fsS -X POST "$BASE_URL/auth/register" \
  -H "Content-Type: application/json" \
  -d "$CREDENTIALS"
```

### 3. Log in

```bash
TOKEN=$(curl -fsS -X POST "$BASE_URL/auth/login" \
  -H "Content-Type: application/json" \
  -d "$CREDENTIALS" \
  | python3 -c 'import json, sys; print(json.load(sys.stdin)["access_token"])')
```

### 4. Create a training session

```bash
STARTS_AT=$(python3 -c 'from datetime import datetime, timedelta, timezone; print((datetime.now(timezone.utc) + timedelta(days=1)).isoformat())')

SESSION_ID=$(curl -fsS -X POST "$BASE_URL/training-sessions" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"title\":\"Morning Strength\",\"starts_at\":\"$STARTS_AT\",\"capacity\":1}" \
  | python3 -c 'import json, sys; print(json.load(sys.stdin)["id"])')
```

### 5. Book a place

```bash
BOOKING=$(curl -fsS -X POST \
  "$BASE_URL/training-sessions/$SESSION_ID/bookings" \
  -H "Authorization: Bearer $TOKEN")

printf '%s\n' "$BOOKING" | python3 -m json.tool
```

The first booking should have the `confirmed` status.

### 6. View personal bookings

```bash
curl -fsS "$BASE_URL/bookings/me" \
  -H "Authorization: Bearer $TOKEN" \
  | python3 -m json.tool
```

### 7. Cancel the booking

```bash
BOOKING_ID=$(printf '%s' "$BOOKING" \
  | python3 -c 'import json, sys; print(json.load(sys.stdin)["id"])')

curl -fsS -X DELETE \
  "$BASE_URL/training-sessions/$SESSION_ID/bookings/$BOOKING_ID" \
  -H "Authorization: Bearer $TOKEN" \
  | python3 -m json.tool
```

The returned booking should have the `cancelled` status.

## Local development

### Prerequisites

- Python 3.14.6 or a compatible Python 3.14 patch release.
- uv.
- Make.
- Docker with Docker Compose v2.

### Start the development environment

```bash
make dev
```

The development target installs locked dependencies, initializes local
configuration, starts PostgreSQL, applies migrations, and runs Uvicorn
with automatic reload.

The local development API uses port `8001` by default.

| Service | Default address |
|---|---|
| Local development API | `http://localhost:8001` |
| Containerized API | `http://localhost:8002` |
| Development PostgreSQL | `127.0.0.1:55432` |

### Individual development commands

| Command | Purpose |
|---|---|
| `make setup` | Install locked dependencies |
| `make init-env` | Initialize local environment configuration |
| `make db-up` | Start the development database |
| `make migrate` | Apply Alembic migrations |
| `make run` | Start the local development server |
| `make format` | Apply Ruff fixes and formatting |
| `make inspect-sql` | Inspect the waitlist SQL query |
| `make build-image` | Build the application image |

## Testing

Install the development dependencies before running the test suite.

```bash
make setup
```

### Run the complete quality check

```bash
make check
```

This runs Ruff, formatting checks, strict mypy, migration verification,
and the pytest suite with coverage reporting.

### Test commands

| Command | Purpose |
|---|---|
| `make test-unit` | Run unit tests |
| `make test-sqlite` | Run SQLite integration tests |
| `make test-postgres` | Run PostgreSQL-marked tests |
| `make test` | Run the full suite with coverage |
| `make check` | Run static analysis and the full suite |
| `make check-image` | Verify the runtime image and migrations |
| `make check-api` | Test a running API on port 8001 |
| `make check-api-container` | Build and test the containerized API |
| `make check-observability` | Verify correlation IDs and JSON request logs |
| `make verify` | Run the complete verification workflow |

PostgreSQL tests use a separate Compose project with an isolated
database.

The test workflow applies migrations, rolls them back, reapplies them,
and checks for schema differences.

Branch coverage is enabled. The required total coverage threshold
is 80%.

### Verify FIFO promotion against a running API

With the containerized API running, execute:

```bash
PYTEST_ADDOPTS="-k test_cancel_promotes_first_waiter_once" \
make check-api API_PORT=8002
```

This scenario creates three users and a training session with one
available place. It verifies queue ordering, concurrent cancellation
retries, automatic promotion, and rebooking at the back of the queue.

Live API checks create test accounts and training sessions in the
target database. Run them against a development or evaluation instance.

## Observability

HTTP requests produce structured JSON logs with a unique correlation ID.

The application returns the correlation ID through the
`X-Correlation-ID` response header.

```bash
curl -i http://localhost:8002/health/ready
```

Inspect application logs:

```bash
docker compose logs --tail=30 api
```

Example request log:

```json
{
  "event": "http_request_completed",
  "method": "GET",
  "route": "/health/ready",
  "status_code": 200,
  "duration_ms": 17.23,
  "correlation_id": "59c31ed5-3d70-4757-89b0-fb8a5a414c50",
  "logger": "classqueue.api.request_logging",
  "level": "info",
  "timestamp": "2026-12-07T18:26:38.337926Z"
}
```

### Health check behavior

| Database state | Liveness | Readiness |
|---|---|---|
| Available | `200` | `200` |
| Unavailable | `200` | `503` |
| Recovered | `200` | `200` |

Liveness indicates that the application can respond to requests.

Readiness includes a database availability check.

Run the automated observability verification:

```bash
make check-observability
```

## Continuous integration

GitHub Actions runs the verification workflow on pushes, pull requests,
and manual dispatches.

The workflow installs the locked dependencies and executes:

```bash
make verify
```

The verification workflow includes:

- Ruff linting and formatting checks.
- Strict mypy type checking.
- Alembic migration verification.
- Unit, integration, and API tests.
- Coverage threshold enforcement.
- Docker image verification.
- Tests against the running containerized API.
- Structured logging verification.

The workflow definition is available in
[.github/workflows/ci.yml](.github/workflows/ci.yml).

## Design decisions

### PostgreSQL row-level locking

A shared database lock coordinates booking and cancellation requests
across application workers.

The tradeoff is that requests targeting the same training session
must wait for one another.

### Repository contracts

Services depend on explicit repository contracts. Persistence details
remain inside SQLAlchemy implementations.

This introduces additional types and interfaces while keeping database
queries separate from business decisions.

### Partial unique index

A partial unique index protects active booking uniqueness while allowing
multiple cancelled bookings to remain in the history.

### PostgreSQL integration tests

Testing against PostgreSQL exercises database-specific behavior,
including row locks, constraints, and transaction boundaries.

These tests require more setup and execution time than isolated
in-memory tests.

## Future improvements

- Introduce instructor and administrator roles.
- Send notifications when a waitlisted booking is promoted.
- Add training session cancellation and rescheduling.
- Evaluate additional indexes using measured query plans.
- Add metrics and distributed tracing.
- Introduce a retrieval-based assistant for booking policy questions
  with references to the underlying documentation.