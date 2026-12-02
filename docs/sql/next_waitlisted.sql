-- Pick a training that currently has a waiting list.
SELECT training_session_id AS session_id
FROM bookings
WHERE status = 'waitlisted'
ORDER BY id DESC
LIMIT 1
\gset

EXPLAIN (ANALYZE, BUFFERS)
SELECT id
FROM bookings
WHERE training_session_id = :'session_id'::uuid
  AND status = 'waitlisted'
ORDER BY id
LIMIT 1;