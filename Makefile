.PHONY: dev db test lint

dev:
	sh scripts/dev.sh

db:
	docker compose up -d db

test: db
	cd backend && .venv/Scripts/python -m pytest -q || cd backend && .venv/bin/python -m pytest -q
	npm test --prefix frontend

lint:
	cd backend && .venv/Scripts/ruff check app tests || cd backend && .venv/bin/ruff check app tests
	cd frontend && npx tsc -b
