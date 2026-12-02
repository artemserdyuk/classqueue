#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

image="classqueue:local"

uid=$(docker run --rm "$image" id -u)
if [[ "$uid" != "10001" ]]; then
    echo "Expected runtime UID 10001, got $uid" >&2
    exit 1
fi
echo "PASS: runtime UID is $uid"

docker run --rm "$image" python -c '
from importlib.util import find_spec
from pathlib import Path

import classqueue

assert classqueue.__file__ is not None
assert Path(classqueue.__file__).is_relative_to("/opt/venv")
assert Path("/app/alembic.ini").is_file()
assert any(Path("/app/migrations/versions").glob("*.py"))
assert not Path("/app/.env").exists()
assert not Path("/app/tests").exists()
assert all(find_spec(name) is None for name in ("pytest", "ruff", "mypy"))
print("PASS: installed package, migrations and runtime contents")
'

# Поднимаем именно собранный образ и ждём HTTP healthcheck.
docker compose up -d --wait --no-build --pull never api

# Проверяем ревизию реальной БД из окружения приложения.
docker compose exec -T api \
    python /app/compose_start.py alembic current --check-heads

echo "PASS: container API is up and PostgreSQL is at the packaged migration heads"