PY ?= .venv/bin/python
BASE ?= $(shell command -v python3.13 || command -v python3)

.PHONY: setup test ci fixtures
setup:
	test -x $(PY) || $(BASE) -m venv .venv
	$(PY) -m pip install -q -r requirements.txt

test:
	PYTHONPATH=src $(PY) -m pytest -q -p no:cacheprovider

ci:
	bash ci/run.sh

fixtures:
	PYTHONPATH=src $(PY) -m tape_qc.fixtures .data/fixtures
