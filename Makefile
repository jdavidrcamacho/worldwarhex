.DEFAULT_GOAL := run-tests

.PHONY: run-tests fix-format play-game

run-tests:
	poetry run python -B -m unittest discover -s tests -t .

fix-format:
	poetry run ruff check --fix src tests
	poetry run ruff format src tests

play-game:
	PYTHONPATH=src poetry run python -B -m world
