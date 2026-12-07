# ClassQueue — Technical Walkthrough

This walkthrough follows a booking request through ClassQueue and explains
how the application maintains consistent booking and waitlist state when
multiple users compete for the same place.

Estimated walkthrough time: 10 minutes, including the referenced code examples.

For installation instructions and API examples, see the
[README](../README.md).

## 1. Domain and business problem

ClassQueue manages bookings for group training sessions.

Every training session has a fixed capacity and a scheduled start time.
When all available places are occupied, additional users join a
first-in, first-out (FIFO) waiting list.

The main challenge is maintaining consistent booking state when multiple
requests arrive concurrently.

Consider a training session with one available place.

| Action | Alice | Bob | Carol |
|---|---|---|---|
| Alice books | Confirmed | — | — |
| Bob books | Confirmed | Waitlisted | — |
| Carol books | Confirmed | Waitlisted | Waitlisted |
| Alice cancels | Cancelled | Confirmed | Waitlisted |
| Alice books again | Waitlisted | Confirmed | Waitlisted |
| Bob cancels | Waitlisted | Cancelled | Confirmed |

Carol receives the next available place because she entered the queue
before Alice's replacement booking.

The application must preserve several business invariants:

- Confirmed bookings must never exceed training capacity.
- A user can have at most one active booking per training session.
- Cancellation must preserve the order of the waiting list.
- Repeating a cancellation must not promote another user.
- Booking and active cancellation must occur before the session starts.

The original requirements are documented in the
[design note](design.md).

## 2. Domain model

The application has four main entities.

| Entity | Responsibility |
|---|---|
| User | Represents an application account. |
| RefreshSession | Tracks a refresh token and its rotation family. |
| TrainingSession | Defines a training event, its creator, start time and capacity. |
| Booking | Represents a user's participation in a training session. |

A booking stores one of three statuses:

- `confirmed`
- `waitlisted`
- `cancelled`

A cancelled booking remains in the database as historical information.

When the same user books again, the application creates a new booking
with a new ID. This preserves the original cancellation history and
places the user at the appropriate position in the queue.

The domain layer defines entities, booking rules, application errors,
and repository contracts.

Relevant files:

- [Domain entities](../src/classqueue/domain/entities.py)
- [Booking rules](../src/classqueue/domain/booking.py)
- [Repository contracts](../src/classqueue/domain/repositories.py)
- [Domain errors](../src/classqueue/domain/errors.py)
- [Database models](../src/classqueue/db/models.py)

## 3. Application structure and dependency injection

ClassQueue uses a layered architecture.

```mermaid
flowchart TD
    Client[HTTP client] --> Router[FastAPI routes]
    Router --> Schemas[Pydantic schemas]
    Router --> Services[Application services]
    Services --> Domain[Domain rules]
    Services --> Contracts[Repository contracts]
    Repositories[SQLAlchemy repositories] -. implements .-> Contracts
    Repositories --> DB[(PostgreSQL)]
```

The API layer handles HTTP requests, validation, authentication
dependencies, and response serialization.

The service layer coordinates business operations and defines the
boundaries of each business transaction.

The domain layer describes business entities and the persistence
operations required by the services.

Repository implementations translate those operations into SQLAlchemy
queries.

Application construction is centralized in two files:

- [main.py](../src/classqueue/main.py)
- [bootstrap.py](../src/classqueue/bootstrap.py)

The `create_app()` factory configures logging, creates the application,
registers exception handlers, and includes the API routers.

During application startup, the lifespan initializes database resources
and constructs a dependency container.

FastAPI dependencies retrieve services from this container.

At shutdown, the application disposes of the database engine.

This structure keeps application construction separate from individual
request handlers.

## 4. Following a booking request

Consider an authenticated request to create a booking.

```http
POST /api/v1/training-sessions/{session_id}/bookings
Authorization: Bearer <access_token>
```

Start with the
[training routes](../src/classqueue/api/v1/trainings.py).

FastAPI resolves the current user and the booking service through
[dependencies](../src/classqueue/api/dependencies.py).

The route delegates the operation to the service:

```python
booking = await service.book(session_id=session_id, user_id=user.id)
```

The user ID comes from the authenticated user.

The route then converts the returned domain entity into a
`BookingResponse` using Pydantic.

The main workflow lives in
[BookingService](../src/classqueue/services/bookings.py).

The service opens a repository context and obtains the training session
with a database lock:

```python
async with self._open_repositories() as repos:
    training = await repos.trainings.get_locked(session_id)
```

The service checks whether the training exists, whether its start time
has passed, and whether the user already has an active booking.

It then counts confirmed bookings and calls `initial_booking_status()`
to determine the new booking status.

The training and booking repositories share the same SQLAlchemy session.

The repository context is constructed in
[bootstrap.py](../src/classqueue/bootstrap.py) using
`database.sessions.begin()`.

A successful exit commits the transaction. An exception causes the
transaction to roll back.

The service records the successful booking event after the transaction
has completed.

## 5. The central architectural decision

The most important consistency decision is using the training session
row as the synchronization point for booking and cancellation.

### The race condition

Suppose a training session has one remaining place.

Two requests could independently count the confirmed bookings, observe
the same available place, and both create confirmed bookings.

An ordinary capacity check does not prevent this race.

### The solution

The
[training repository](../src/classqueue/repositories/sql_trainings.py)
uses SQLAlchemy's `with_for_update()` operation.

The corresponding SQL follows this pattern:

```sql
SELECT *
FROM training_sessions
WHERE id = :session_id
FOR UPDATE;
```

Both booking and cancellation acquire this lock before modifying
booking state.

```mermaid
sequenceDiagram
    participant A as Request A
    participant DB as PostgreSQL
    participant B as Request B

    A->>DB: Lock training session
    DB-->>A: Lock acquired
    B->>DB: Lock the same training session
    Note over B,DB: Request B waits
    A->>DB: Insert confirmed booking
    A->>DB: Commit
    DB-->>B: Lock acquired
    B->>DB: Count confirmed bookings
    DB-->>B: Capacity reached
    B->>DB: Insert waitlisted booking
    B->>DB: Commit
```

The training session provides a stable row to lock even when no
bookings exist yet.

Requests targeting different training sessions can acquire different
row locks and proceed independently.

The service checks the training start time after acquiring the lock.
This matters when a request begins before the deadline but waits until
the training has started.

The consistency guarantee depends on every application workflow that
changes booking capacity following the same locking convention.

### Additional database protection

The [ORM models](../src/classqueue/db/models.py) define a partial
unique index covering active bookings.

Its logical SQL definition is:

```sql
CREATE UNIQUE INDEX uq_bookings_active_user_session
ON bookings (user_id, training_session_id)
WHERE status IN ('confirmed', 'waitlisted');
```

This prevents a user from holding multiple active bookings for the
same training session.

The index protects booking uniqueness. The transaction and locking
strategy protect training capacity.

## 6. Cancellation and FIFO promotion

The cancellation workflow is implemented in
[BookingService.cancel()](../src/classqueue/services/bookings.py).

The service acquires the same training session lock and retrieves a
booking belonging to the authenticated user.

If the booking is already cancelled, the service returns its current
state without performing another promotion.

For an active confirmed booking, the service:

1. Changes the booking status to `cancelled`.
2. Selects the oldest active waitlisted booking, if one exists.
3. Changes its status to `confirmed`.
4. Commits both changes together.

The
[booking repository](../src/classqueue/repositories/sql_bookings.py)
selects the next waiting user in ascending booking ID order.

Booking IDs are assigned after acquiring the training lock. FIFO order
therefore follows admission to the protected booking operation.

If promotion fails, the cancellation is rolled back as part of the
same transaction.

Successful cancellation and promotion events are logged after commit.

## 7. Authentication and session management

Authentication is coordinated by
[AuthService](../src/classqueue/services/auth.py).

The application uses Argon2 password hashing, JWT access tokens, and
opaque refresh tokens.

Access tokens identify authenticated users.

Refresh tokens support session renewal. Their digests are stored in
PostgreSQL together with expiration and revocation information.

Each successful refresh consumes the current refresh token and creates
a replacement within the same token family.

The
[refresh session repository](../src/classqueue/repositories/sql_refresh_sessions.py)
locks the root row of the refresh token family before reading the
current token state.

This coordinates concurrent rotation and logout operations.

If a consumed, unexpired refresh token is presented again, the service
revokes the token family.

The service commits the revocation before raising the authentication
error. Raising the error inside the transaction would roll back the
revocation.

## 8. Rejected alternative and tradeoff

An alternative concurrency strategy is an application-level
`asyncio.Lock`.

A local lock can coordinate participating coroutines within one event
loop. It is straightforward to implement for a single-process
application.

However, separate application workers maintain separate memory.
A lock created in one worker cannot coordinate booking operations
running in another worker.

This makes a process-local lock unsuitable as the sole consistency
mechanism for this design.

PostgreSQL row-level locking allows application workers connected to
the same database to coordinate through a shared resource.

The tradeoff is contention.

Requests targeting a popular training session must wait for the
current transaction to finish. Long-running transactions could
increase response times.

The design keeps the protected operation focused on database access
and booking decisions. External notifications could be added later
through a separate delivery mechanism.

For the current booking requirements, preserving capacity and queue
consistency justifies the additional coordination cost.

## 9. Testing and operational verification

The project combines unit tests, database integration tests, and HTTP
API tests.

Three representative scenarios are available in
[test_training_bookings.py](../tests/api/test_training_bookings.py):

- `test_simultaneous_bookings_share_one_place`
- `test_cancel_promotes_first_waiter_once`
- `test_newcomer_cannot_pass_existing_waiter`

These tests verify the resulting booking state through the API.

With the containerized application running and development dependencies
installed, execute:

```bash
PYTEST_ADDOPTS="-k 'test_simultaneous_bookings_share_one_place or test_cancel_promotes_first_waiter_once or test_newcomer_cannot_pass_existing_waiter'" \
make check-api API_PORT=8002
```

Run the complete verification workflow with:

```bash
make verify
```

The workflow includes static analysis, migration checks, coverage
enforcement, container verification, API tests, and logging checks.

Structured JSON logs and correlation IDs connect individual HTTP
requests with their application events.

## Conclusion

ClassQueue demonstrates how a relatively small domain can introduce
meaningful consistency and concurrency requirements.

The key architectural choice is coordinating booking operations through
a shared PostgreSQL transaction and training session lock.

This keeps capacity checks, booking changes, and FIFO promotion
consistent while preserving clear responsibilities across application
layers.