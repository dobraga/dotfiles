.PHONY: dev lint format test build hooks hooks-install audit

dev:
	uv sync --all-groups
	uv run prek install

lint:
	uv run task lint && uv run ty check src/

format:
	uv run task format

test:
	uv run task test

build:
	uv build

hooks:
	uv run prek run --all-files

audit:
	uv run pip-audit
