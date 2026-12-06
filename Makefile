.PHONY: test ingest quality coverage
PYTHON ?= python3

test:
	$(PYTHON) -m unittest discover -s ingestion/tests -v

quality:
	bash scripts/check-quality.sh

coverage:
	bash scripts/check-quality.sh --coverage

ingest:
	$(PYTHON) -m ingestion.weather.current
