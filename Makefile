.PHONY: test ingest quality
PYTHON ?= python3

test:
	$(PYTHON) -m unittest discover -s ingestion/tests -v

quality:
	bash scripts/check-quality.sh

ingest:
	$(PYTHON) -m ingestion.weather.current
