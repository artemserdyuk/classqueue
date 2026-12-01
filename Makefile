.PHONY: setup format check test test-unit

setup:
	uv sync --locked

format:
	uv run --locked ruff check --fix .
	uv run --locked ruff format .

check:
	uv run --locked ruff check .
	uv run --locked ruff format --check .
	uv run --locked mypy src tests
	$(MAKE) test

.PHONY: test-sqlite test-postgres

test:
	bash scripts/test_with_postgres.sh --cov=classqueue --cov-report=term-missing

test-sqlite:
	uv run --locked pytest -q -m sqlite

test-postgres:
	bash scripts/test_with_postgres.sh -q -m postgres

test-unit:
	uv run --locked pytest -q tests/unit


.PHONY: init-env db-up migrate

init-env:
	@test -f .env || cp .env.example .env

db-up:
	docker compose up -d --wait db

migrate:
	uv run --locked alembic upgrade head