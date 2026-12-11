.DEFAULT_GOAL := run-tests

.PHONY: run-tests fix-format

run-tests:
	poetry run python -B -m unittest discover -s tests

fix-format:
	poetry run ruff check --fix src tests
	poetry run ruff format src tests
