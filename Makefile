# Makefile for development workflows.
# GitHub Actions call uv directly, not this Makefile.

.DEFAULT_GOAL := default

.PHONY: default install lint test upgrade build docs docs-serve clean

default: install lint test

install:
	uv sync --locked --all-extras --dev

lint:
	uv run devtools/lint.py

test:
	uv run pytest

upgrade:
	uv lock --upgrade
	uv sync --locked --all-extras --dev

build:
	uv build

# The docs site. Its pages are in docs/site, and mkdocs.yml lists them. The first line draws the
# pictures from the code on the pages.
docs:
	uv run python devtools/docs_pictures.py
	uv run --group docs zensical build --clean --strict

docs-serve:
	uv run --group docs zensical serve

clean:
	uv run python -c "import shutil; [shutil.rmtree(p, ignore_errors=True) for p in ('dist', '.pytest_cache')]"
