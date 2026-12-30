.DEFAULT_GOAL := run-tests

.PHONY: help run-tests fix-format run-wwh

help:
	@echo "Available targets:"
	@echo "  run-wwh      Run the World War Hex game"
	@echo "  run-tests    Run all tests"
	@echo "  fix-format   Fix code formatting"

run-wwh:
	PYTHONPATH=src poetry run python -B -m world

run-tests:
	poetry run python -B -m unittest discover -s tests -t .

fix-format:
	poetry run ruff check --fix src tests
	poetry run ruff format src tests
