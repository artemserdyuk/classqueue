# ClassQueue design

## Purpose and scope

ClassQueue lets authenticated users create group training sessions and book places.
A full session accepts bookings into a first-in, first-out waiting list.
The core release is a single backend service for booking and waitlist management.
Payments, notifications, and a frontend are outside its scope.
If time permits after the core release, a retrieval-based assistant will answer
questions about booking policies and cite the relevant policy text.

## Booking rules

- A session has a start time and a positive, fixed capacity.
- Before the start time, a user may book a place or cancel their own active booking.
  An active booking is either confirmed or waitlisted.
- Each user may have at most one active booking per session. A duplicate request
  returns a conflict. After cancellation, a user may book again at the back of the queue.
- If a place is available, the booking is confirmed. Otherwise it is waitlisted.
- Cancelling a confirmed booking promotes the oldest active waitlisted booking,
  if one exists. Cancelling a waitlisted booking does not trigger promotion.
- Queue order follows ascending booking ID, assigned after acquiring the session lock.
  Concurrent requests are ordered by admission to the booking transaction.

## Data model

- User — ID, unique email, password hash.
- RefreshSession — user ID, refresh-token digest, expiry, revocation information.
- TrainingSession — ID, creator ID, title, start time, capacity.
- Booking — integer ID, user ID, training session ID, status, creation time.
  A partial unique index on user ID and training session ID covers confirmed and
  waitlisted rows. Cancelled rows remain available as history.

## Architecture and consistency

FastAPI routes validate input with Pydantic v2 and obtain the current user through
dependency injection. Services own booking decisions and transaction boundaries.
Repositories perform database operations with SQLAlchemy 2.x async and PostgreSQL.

Booking and cancellation acquire a row lock on the same training session before
reading availability or changing bookings. Cancellation and promotion commit
together. Operations on different training sessions can proceed independently.

## Deployment and verification

Docker Compose starts PostgreSQL, applies Alembic migrations, and starts the API.
JWT access tokens and rotating refresh tokens protect authenticated workflows.
The API emits structured JSON logs with a request correlation ID.
GitHub Actions runs Ruff, strict mypy, pytest with an 80% coverage gate, and a Docker
build. PostgreSQL integration tests exercise simultaneous bookings for the last place.