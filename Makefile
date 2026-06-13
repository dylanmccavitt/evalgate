.PHONY: install test lint fmt eval

install:    ## Create venv and install dev deps
	uv sync --extra dev

test:       ## Run the test suite
	uv run pytest

lint:       ## Lint with ruff
	uv run ruff check

fmt:        ## Format with ruff
	uv run ruff format

eval:       ## Run the example eval suite (available once the runner slice lands)
	uv run evalgate run examples/trading-agent/evals
