.DEFAULT_GOAL := help

.PHONY: help run-tests fix-format run-wwh run-simulation

help:
	@echo "Available targets:"
	@echo "  run-wwh           Run the World War Hex game"
	@echo "  run-tests         Run all tests"
	@echo "  run-simulation    Run computer matches (ARGS=--help for options)"
	@echo "  fix-format        Fix code formatting"

run-wwh:
	PYTHONPATH=src poetry run python -B -m world

run-tests:
	poetry run python -B -m unittest discover -s tests -t .

run-simulation:
	PYTHONPATH=src poetry run python -B -m world.simulate $(ARGS)

fix-format:
	poetry run ruff check --fix src tests
	poetry run ruff format src tests
