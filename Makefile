PYTHON := $(shell if [ -x .venv/bin/python ]; then echo .venv/bin/python; else echo python3; fi)
export KEEL_LLM_PROVIDER ?= mock
export KEEL_EMBEDDER ?= auto
export KEEL_NOTION_MODE ?= mock
export KEEL_SLACK_MODE ?= mock

.PHONY: install demo eval test lint ui ci

install:
	$(PYTHON) -m pip install -e ".[dev]"

demo:
	$(PYTHON) -m keel demo

eval:
	$(PYTHON) -m keel eval --gate

lint:
	$(PYTHON) -m ruff check src tests app
	$(PYTHON) -m ruff format --check src tests app

test: lint
	$(PYTHON) -m pytest

ui:
	$(PYTHON) -m streamlit run app/streamlit_app.py --server.port 8741 --server.address 0.0.0.0 --server.headless true

ci: test eval
