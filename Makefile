.PHONY: check lint unit integration

check:
	@$(MAKE) --no-print-directory -j3 lint unit integration

lint:
	uv run ruff check .

unit:
	uv run pytest -q tests/unit

integration:
	uv run pytest -q -n 6 tests/integration
