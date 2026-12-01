.PHONY: install test lint format migrate up down

install:
	python -m pip install -e "backend[dev]"

test:
	pytest

lint:
	ruff check backend
	ruff format --check backend

format:
	ruff check --fix backend
	ruff format backend

migrate:
	cd backend && alembic upgrade head

up:
	docker compose up --build

down:
	docker compose down
