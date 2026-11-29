PYTHON ?= python
PIP ?= pip

.PHONY: install dev lint typecheck test check docker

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

check: lint typecheck test

docker:
	docker build -t saans:local .
