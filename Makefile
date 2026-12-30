.PHONY: check lint types unit integration

check:
	@$(MAKE) --no-print-directory -j4 lint types unit integration

lint:
	uv run ruff check .

types:
	uv run mypy

unit:
	uv run pytest -q tests/unit

integration:
	uv run pytest -q -n 6 tests/integration
