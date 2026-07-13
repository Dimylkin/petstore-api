PYTEST = uv run --group test -- python -m pytest
POSTGRES_IMAGE ?= postgres:16-alpine
REDIS_IMAGE ?= redis:7-alpine

.PHONY: sync start test-unit test-integration test-coverage test-all

sync:
	uv sync --group test

start:
	PYTHONPATH=. uv run python -m uvicorn src.app.main:app --host 127.0.0.1 --port 8000 --reload

test-unit:
	$(PYTEST) test/unit -v

test-integration:
	POSTGRES_IMAGE=$(POSTGRES_IMAGE) REDIS_IMAGE=$(REDIS_IMAGE) $(PYTEST) test/integration -v

test-coverage:
	POSTGRES_IMAGE=$(POSTGRES_IMAGE) REDIS_IMAGE=$(REDIS_IMAGE) $(PYTEST) test --cov=src --cov-report=term --cov-report=term-missing:skip-covered --cov-fail-under=80

test-all:
	POSTGRES_IMAGE=$(POSTGRES_IMAGE) REDIS_IMAGE=$(REDIS_IMAGE) $(PYTEST) test -v

.PHONY: test-migrations

test-migrations:
	POSTGRES_IMAGE=$(POSTGRES_IMAGE) $(PYTEST) test/integration/database/postgres/test_migrations.py -v
