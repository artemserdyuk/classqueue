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

test:
	uv run --locked pytest --cov=classqueue --cov-report=term-missing

test-unit:
	uv run --locked pytest -q tests/unit