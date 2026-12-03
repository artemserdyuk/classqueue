#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

api_port="$(docker compose port api 8000 | awk -F: 'NR == 1 { print $NF }')"
base_url="http://127.0.0.1:${api_port}"

work_dir="$(mktemp -d)"

trap 'rm -rf "$work_dir"' EXIT

curl -fsS \
    -D "$work_dir/headers" \
    -o "$work_dir/body" \
    "$base_url/health/ready"

request_id="$(
    awk 'tolower($1) == "x-correlation-id:" {
        sub(/\r$/, "", $2)
        print $2
    }' "$work_dir/headers"
)"

if [[ -z "$request_id" ]]; then
    echo "Missing X-Correlation-ID response header." >&2
    exit 1
fi

for attempt in {1..20}; do
    docker compose logs \
        --no-color \
        --no-log-prefix \
        --tail 1000 \
        api > "$work_dir/api.log"

    if grep -F "$request_id" "$work_dir/api.log" \
        | grep -q "http_request_completed"; then
        break
    fi

    sleep 0.25
done

uv run --locked python - "$request_id" "$work_dir" <<'PY'
import json
import sys
from pathlib import Path
from uuid import UUID

request_id = sys.argv[1]
work_dir = Path(sys.argv[2])

assert UUID(request_id).version == 4

body = json.loads(
    (work_dir / "body").read_text(encoding="utf-8")
)

assert body == {"status": "ok"}

events = []

for line in (work_dir / "api.log").read_text(
    encoding="utf-8"
).splitlines():
    if request_id not in line:
        continue

    event = json.loads(line)

    if event.get("correlation_id") == request_id:
        events.append(event)

completed = [
    event
    for event in events
    if event.get("event") == "http_request_completed"
]

assert len(completed) == 1, completed

event = completed[0]

assert event["method"] == "GET"
assert event["route"] == "/health/ready"
assert event["status_code"] == 200
assert event["level"] == "info"
assert event["duration_ms"] >= 0
assert event["timestamp"]

print("PASS: readiness returned HTTP 200")
print("PASS: correlation ID is a valid UUIDv4")
print("PASS: JSON log matches the HTTP response")
print("PASS: request duration is recorded")
print(f"Correlation ID: {request_id}")
PY