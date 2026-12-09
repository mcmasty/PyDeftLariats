.PHONY: help install check lint format typecheck pyrefly-baseline test test-all coverage \
        clean clean-build clean-pyc clean-test docs docs-build servedocs dist release
.DEFAULT_GOAL := help

PYTHON_VERSIONS := 3.12 3.13 3.14 3.15

define BROWSER_PYSCRIPT
import os, webbrowser, sys

from urllib.request import pathname2url

webbrowser.open("file://" + pathname2url(os.path.abspath(sys.argv[1])))
endef
export BROWSER_PYSCRIPT

define PRINT_HELP_PYSCRIPT
import re, sys

for line in sys.stdin:
	match = re.match(r'^([a-zA-Z_-]+):.*?## (.*)$$', line)
	if match:
		target, help = match.groups()
		print("%-20s %s" % (target, help))
endef
export PRINT_HELP_PYSCRIPT

BROWSER := uv run --no-project python -c "$$BROWSER_PYSCRIPT"

help:
	@uv run --no-project python -c "$$PRINT_HELP_PYSCRIPT" < $(MAKEFILE_LIST)

install: ## create .venv with the package and the dev tools
	uv sync

check: lint typecheck coverage ## run every quality gate (the same command CI runs)

lint: ## ruff lint and format check
	uv run ruff check .
	uv run ruff format --check .

format: ## apply ruff's safe fixes and formatting
	uv run ruff check --fix .
	uv run ruff format .

typecheck: ## pyrefly; fails on errors missing from pyrefly-baseline.json, and on stale baseline entries
	uv run pyrefly check --error-stale-baseline

pyrefly-baseline: ## rewrite pyrefly-baseline.json; do this only after fixing errors, never to hide new ones
	uv run pyrefly check --update-baseline

test: ## run tests quickly with the default Python
	uv run python -m unittest discover -s tests

test-all: ## run tests on every supported Python version
	@for v in $(PYTHON_VERSIONS); do \
		echo "== Python $$v"; \
		uv run --isolated --no-dev --python $$v python -m unittest discover -s tests || exit 1; \
	done

coverage: ## run tests under coverage; fails below fail_under in pyproject.toml
	uv run coverage run -m unittest discover -s tests
	uv run coverage report

clean: clean-build clean-pyc clean-test ## remove all build, test, coverage and Python artifacts

clean-build: ## remove build artifacts
	rm -fr build/
	rm -fr dist/
	rm -fr .eggs/
	find . -name '*.egg-info' -not -path './.venv/*' -exec rm -fr {} +
	find . -name '*.egg' -not -path './.venv/*' -exec rm -f {} +

clean-pyc: ## remove Python file artifacts
	find . -name '*.pyc' -not -path './.venv/*' -exec rm -f {} +
	find . -name '*.pyo' -not -path './.venv/*' -exec rm -f {} +
	find . -name '*~' -not -path './.venv/*' -exec rm -f {} +
	find . -name '__pycache__' -not -path './.venv/*' -exec rm -fr {} +

clean-test: ## remove test and coverage artifacts
	rm -f .coverage
	rm -fr htmlcov/
	rm -fr .pytest_cache
	rm -fr .ruff_cache

docs-build: ## build the Sphinx HTML documentation; warnings are errors
	uv run $(MAKE) -C docs clean
	uv run $(MAKE) -C docs html SPHINXOPTS=-W

docs: docs-build ## build the documentation and open it in a browser
	$(BROWSER) docs/_build/html/index.html

servedocs: docs ## compile the docs watching for changes
	uv run watchmedo shell-command -p '**/*.rst;**/*.md' -c '$(MAKE) -C docs html' -R -D .

dist: clean ## builds source and wheel package
	uv build
	ls -l dist

release: dist ## package and upload a release
	uv run twine upload --repository PyDeftLariats dist/*
