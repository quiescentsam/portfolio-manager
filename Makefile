# Single-command workflow for a local, single-user install.
# Run from the repository root. Requires uv (Python 3.12) and Node.js.

.PHONY: install build run test lint

install:
	cd backend && uv venv -q --python 3.12 .venv && VIRTUAL_ENV=.venv uv pip install -q -e ".[dev]"
	cd frontend && npm install

build:
	cd frontend && npm run build

# Builds the UI if needed, then starts the app at http://127.0.0.1:8000
run: build
	cd backend && .venv/bin/python -m app

test:
	cd backend && .venv/bin/python -m pytest -q
	cd frontend && npx vitest run

lint:
	cd backend && .venv/bin/ruff check .
	cd frontend && npm run lint && npm run typecheck
