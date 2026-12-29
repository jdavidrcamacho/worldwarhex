.DEFAULT_GOAL := run-tests

.PHONY: run-tests fix-format run-game

run-tests:
	poetry run python -B -m unittest discover -s tests -t .

fix-format:
	poetry run ruff check --fix src tests
	poetry run ruff format src tests

run-game:
	PYTHONPATH=src poetry run python -B -m world

.PHONY: native run-native test-native test-native-ui
native:
	$(MAKE) -C cpp all

run-native: native
	./cpp/world-war-hex

test-native:
	$(MAKE) -C cpp test

test-native-ui:
	$(MAKE) -C cpp test-ui
