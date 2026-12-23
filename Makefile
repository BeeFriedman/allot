PYTHON ?= python3.12
VENV := backend/.venv
BIN := .venv/bin
RELOAD := --reload --reload-dir allot

.PHONY: help install install-backend install-frontend lock \
	test test-backend test-frontend \
	lint lint-backend lint-frontend \
	run run-real run-backend run-frontend migrate

help:
	@echo "make install  Install backend and frontend dependencies"
	@echo "make lock     Update the backend lock file after changing dependencies"
	@echo "make test     Run all tests"
	@echo "make lint     Run all linters and type checks"
	@echo "make migrate  Create the database, or back it up and update its schema"
	@echo "make run      Start the app at http://127.0.0.1:5173 with a development database"
	@echo "make run-real Start the app with your real budget, data/allot.db"

install: install-backend install-frontend

install-backend:
	$(PYTHON) -m venv $(VENV)
	cd backend && $(BIN)/python -m pip install --disable-pip-version-check --require-hashes -r requirements.lock
	cd backend && $(BIN)/python -m pip install --disable-pip-version-check --no-deps --no-build-isolation -e .
	cd backend && $(BIN)/python -m pip check

install-frontend:
	cd frontend && npm ci --no-audit --no-fund

# Refreshes the backend lock after editing pyproject.toml. Existing pins are kept;
# use "make lock UPGRADE=--upgrade" to move to newer releases.
lock:
	cd backend && $(BIN)/python -m uv pip compile pyproject.toml --extra dev --universal \
		--python-version 3.12 --generate-hashes $(UPGRADE) \
		--custom-compile-command "make lock" -o requirements.lock

test: test-backend test-frontend

test-backend:
	cd backend && $(BIN)/python -m pytest

test-frontend:
	cd frontend && npm test

lint: lint-backend lint-frontend

lint-backend:
	cd backend && $(BIN)/ruff check . && $(BIN)/ruff format --check .

lint-frontend:
	cd frontend && npm run lint

migrate:
	cd backend && $(BIN)/python -m allot.db

# Runs both servers side by side; Ctrl-C stops both.
run:
	@$(MAKE) -j2 run-backend run-frontend

# No auto-reload, so code that is still being edited never touches the real budget.
run-real:
	@$(MAKE) -j2 run-backend run-frontend ALLOT_DB=data/allot.db RELOAD=

run-backend:
	cd backend && ALLOT_DB="$${ALLOT_DB:-data/dev.db}" $(BIN)/python -m uvicorn allot.main:app $(RELOAD) --host 127.0.0.1 --port 8000

run-frontend:
	cd frontend && npm run dev
