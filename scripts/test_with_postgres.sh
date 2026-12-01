#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

# A separate Compose project for this test run.
compose=(docker compose -p "classqueue-test-$$" -f compose.test.yaml)

cleanup() {
    "${compose[@]}" down
}
trap cleanup EXIT

"${compose[@]}" up -d --wait db

address=$("${compose[@]}" port db 5432)
port=${address##*:}

export CLASSQUEUE_DATABASE_URL="postgresql+asyncpg://classqueue_test:test_only@127.0.0.1:${port}/classqueue_test"
export TEST_POSTGRES_URL="$CLASSQUEUE_DATABASE_URL"

# Verify both directions of the migration on a fresh test database.
uv run --locked alembic upgrade head
uv run --locked alembic downgrade base

remaining_tables=$(
    "${compose[@]}" exec -T db psql -U classqueue_test -d classqueue_test -Atc \
        "SELECT count(*) FROM pg_tables
         WHERE schemaname = 'public' AND tablename <> 'alembic_version'"
)
if [[ "$remaining_tables" != "0" ]]; then
    echo "Downgrade left application tables in the test database." >&2
    exit 1
fi

uv run --locked alembic upgrade head
uv run --locked alembic check

# Forward selectors and coverage arguments from the Makefile.
uv run --locked pytest "$@"