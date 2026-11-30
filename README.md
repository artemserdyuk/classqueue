# ClassQueue

ClassQueue is a backend service for booking places in group training sessions.
When a session is full, new bookings join a waiting list. Cancelling a confirmed
booking promotes the first person in that queue.

The [design note](docs/design.md) describes the booking rules, data model,
architecture, and deployment plan.