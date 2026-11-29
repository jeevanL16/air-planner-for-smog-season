PYTHON ?= python
PIP ?= pip

.PHONY: install dev lint typecheck test test-js check docker audit

install:
	$(PIP) install -r requirements-dev.txt

dev:
	PYTHONPATH=src $(PYTHON) -m uvicorn saans.main:app --reload --host 127.0.0.1 --port 7860

lint:
	ruff check src tests
	ruff format --check src tests

typecheck:
	mypy --strict src

test:
	pytest -m "not e2e" --cov=src/saans --cov-fail-under=85

test-js:
	node --test tests/js/*.test.mjs

check: lint typecheck test test-js

docker:
	docker build -t saans:local .

audit:
	bash scripts/audit.sh
