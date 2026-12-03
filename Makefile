.PHONY: setup format check test test-unit

setup:
	uv sync --locked

format:
	uv run --locked ruff check --fix .
	uv run --locked ruff format .

check:
	uv run --locked ruff check .
	uv run --locked ruff format --check .
	uv run --locked mypy src tests scripts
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
	uv run --locked python scripts/init_env.py

db-up:
	docker compose up -d --wait db

migrate:
	uv run --locked alembic upgrade head


.PHONY: run dev

API_PORT ?= 8001

run:
	uv run --locked uvicorn classqueue.main:create_app --factory --reload --port $(API_PORT)

dev:
	$(MAKE) setup
	$(MAKE) init-env
	$(MAKE) db-up
	$(MAKE) migrate
	$(MAKE) run

.PHONY: check-refresh

check-refresh:
	CLASSQUEUE_E2E_BASE_URL=http://127.0.0.1:$(API_PORT) uv run --locked pytest -q tests/api/test_refresh.py


.PHONY: check-api

check-api:
	CLASSQUEUE_E2E_BASE_URL=http://127.0.0.1:$(API_PORT) \
	uv run --locked pytest -v \
		tests/api/test_login.py \
		tests/api/test_refresh.py \
		tests/api/test_training_bookings.py \
		tests/api/test_health.py

.PHONY: inspect-sql

inspect-sql:
	docker compose exec -T db psql -v ON_ERROR_STOP=1 -U classqueue -d classqueue < docs/sql/next_waitlisted.sql


CLASSQUEUE_CONTAINER_PORT ?= 8002
export CLASSQUEUE_CONTAINER_PORT

.PHONY: build-image check-image check-api-container

build-image:
	docker compose build api

check-image: build-image
	bash scripts/check_image.sh

check-api-container: check-image
	$(MAKE) check-api API_PORT=$(CLASSQUEUE_CONTAINER_PORT)


.PHONY: check-observability

check-observability: check-image
	bash scripts/check_observability.sh


.PHONY: verify

verify: check check-api-container check-observability