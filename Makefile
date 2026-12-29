-include .env
export

.PHONY: check lint types test
check: lint types test

lint:
	uv run ruff check .
	uv run ruff format --check .
	npm run lint
	npm run format:check

types:
	uv run mypy
	npm run types

test:
	uv run pytest
