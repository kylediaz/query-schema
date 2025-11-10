.PHONY: help install dev services up down logs clean test test-v monitor api docs browse-local

# Default target
help:
	@echo "Query Schema - Available Commands"
	@echo ""
	@echo "Setup:"
	@echo "  make install       Install dependencies"
	@echo "  make dev           Install with dev dependencies"
	@echo ""
	@echo "Services:"
	@echo "  make services      Start PostgreSQL"
	@echo "  make up            Start all services with Tilt"
	@echo "  make down          Stop all services"
	@echo "  make logs          Show service logs"
	@echo ""
	@echo "Development:"
	@echo "  make api           Run API server locally"
	@echo "  make monitor       Run TUI monitor"
	@echo "  make docs          Open API documentation"
	@echo ""
	@echo "Testing:"
	@echo "  make test          Run all tests"
	@echo "  make test-unit     Run only unit tests (no external dependencies)"
	@echo "  make test-integration  Run only integration tests (requires services)"
	@echo "  make test-v        Run tests with verbose output"
	@echo "  make test-cov      Run tests with coverage report"
	@echo ""
	@echo "Evaluation:"
	@echo "  make eval          Run TARGET benchmark evaluation"
	@echo "  make analyze       Analyze evaluation results for failures"
	@echo "  make inspect       Inspect TARGET benchmark datasets"
	@echo ""
	@echo "Linting:"
	@echo "  make lint          Run ruff linter"
	@echo "  make lint-fix      Run ruff linter with auto-fix"
	@echo "  make format        Format code with ruff"
	@echo "  make format-check  Check code formatting"
	@echo "  make check         Run all checks (lint + format + test)"
	@echo ""
	@echo "Cleanup:"
	@echo "  make clean         Clean up generated files"

# Installation
install:
	uv pip install -e .

dev:
	uv pip install -e ".[dev]"

# Services
services:
	docker-compose up -d
	@echo ""
	@echo "Services started:"
	@echo "  PostgreSQL: localhost:5432"
	@echo ""
	@echo "Connection string: postgresql://postgres:postgres@localhost:5432/testdb"
	@echo ""
	@echo "Note: Chroma Cloud connection configured via .env file"

up:
	tilt up

down:
	docker-compose down
	@if command -v tilt &> /dev/null; then tilt down 2>/dev/null || true; fi

logs:
	docker-compose logs -f

# Development
api:
	@echo "Starting API server..."
	@echo "API will be available at: http://localhost:8080"
	@echo "API docs at: http://localhost:8080/docs"
	@echo ""
	cd src && PYTHONPATH=. uv run uvicorn api.main:app --reload --host 0.0.0.0 --port 8080

monitor:
	@echo "Starting TUI monitor..."
	@echo "Press 'q' or Ctrl+C to quit"
	@echo ""
	PYTHONPATH=src uv run python src/cli/monitor.py

docs:
	@echo "Opening API documentation in browser..."
	@open http://localhost:8080/docs || xdg-open http://localhost:8080/docs 2>/dev/null || echo "Please visit http://localhost:8080/docs"

# Testing
test:
	@echo "Running tests..."
	uv run pytest

test-unit:
	@echo "Running unit tests (no external dependencies)..."
	@echo "These tests do NOT require PostgreSQL, ChromaDB, or API server"
	@echo ""
	uv run pytest -m "not integration" -v --no-cov

test-integration:
	@echo "Running integration tests..."
	@echo "These tests REQUIRE PostgreSQL and ChromaDB to be running"
	@echo "Start services with: make services"
	@echo ""
	uv run pytest -m "integration" -v

test-v:
	@echo "Running tests with verbose output..."
	uv run pytest -v

test-cov:
	@echo "Running tests with coverage..."
	uv run pytest --cov=src --cov-report=term-missing --cov-report=html
	@echo ""
	@echo "Coverage report generated in htmlcov/index.html"

# Evaluation
eval:
	@echo "Running TARGET benchmark evaluation..."
	@echo "Usage: make eval DATASET=spider SPLIT=test RESULTS=results.json"
	@echo ""
	@if [ -z "$(DATASET)" ]; then \
		echo "Error: DATASET not specified. Example: make eval DATASET=spider"; \
		exit 1; \
	fi
	cd src && PYTHONPATH=. uv run python evals/run_eval.py \
		--dataset $(DATASET) \
		--split $(or $(SPLIT),test) \
		--top-k $(or $(TOP_K),10) \
		--results-file $(or $(RESULTS),../results.json) \
		--parallel-workers $(or $(WORKERS),4)

analyze:
	@echo "Analyzing evaluation results for failures..."
	@if [ -z "$(RESULTS)" ]; then \
		echo "Usage: make analyze RESULTS=results.json"; \
		echo ""; \
		echo "Optional parameters:"; \
		echo "  THRESHOLD=0.0    Recall threshold for failure (default: 0.0 = no correct tables)"; \
		echo "  PARTIAL=1        Show partial failures (some but not all correct)"; \
		echo "  LIMIT=10         Show only first N failures"; \
		echo "  VERBOSE=1        Show all retrieved tables (not just top 5)"; \
		echo "  SCHEMAS=1        Show table schemas and sample data"; \
		echo ""; \
		if [ -f "results.json" ]; then \
			echo "Found results.json, analyzing..."; \
			cd src && PYTHONPATH=. uv run python evals/analyze_failures.py --results-file ../results.json; \
		else \
			echo "Error: No results.json found. Please specify RESULTS=path/to/results.json"; \
			exit 1; \
		fi; \
	else \
		cd src && PYTHONPATH=. uv run python evals/analyze_failures.py \
			--results-file ../$(RESULTS) \
			$(if $(THRESHOLD),--failure-threshold $(THRESHOLD),) \
			$(if $(PARTIAL),--show-partial,) \
			$(if $(LIMIT),--limit $(LIMIT),) \
			$(if $(VERBOSE),--verbose,) \
			$(if $(SCHEMAS),--show-schemas,); \
	fi

inspect:
	@echo "Inspecting TARGET benchmark datasets..."
	@if [ -z "$(DATASET)" ]; then \
		echo "Usage: make inspect DATASET=spider [OPTIONS]"; \
		echo ""; \
		echo "List all datasets:"; \
		echo "  make inspect LIST=1"; \
		echo ""; \
		echo "Inspect specific dataset:"; \
		echo "  make inspect DATASET=spider           # Show metadata"; \
		echo "  make inspect DATASET=spider ALL=1     # Show everything"; \
		echo ""; \
		echo "Options:"; \
		echo "  DATASET=name       Dataset name (spider, bird-validation)"; \
		echo "  SPLIT=test         Data split (test, train, validation)"; \
		echo "  N=5                Number of samples to show"; \
		echo "  METADATA=1         Show metadata and schema"; \
		echo "  CORPUS_STATS=1     Show corpus statistics"; \
		echo "  QUERY_STATS=1      Show query statistics"; \
		echo "  SAMPLES=1          Show sample queries"; \
		echo "  TABLES=1           Show sample tables"; \
		echo "  ALL=1              Show all information"; \
		echo "  LIST=1             List all available datasets"; \
		exit 1; \
	fi; \
	cd src && PYTHONPATH=. uv run python evals/inspect_datasets.py \
		--dataset $(DATASET) \
		$(if $(SPLIT),--split $(SPLIT),) \
		$(if $(N),--n $(N),) \
		$(if $(METADATA),--metadata,) \
		$(if $(CORPUS_STATS),--corpus-stats,) \
		$(if $(QUERY_STATS),--query-stats,) \
		$(if $(SAMPLES),--sample-queries,) \
		$(if $(TABLES),--sample-tables,) \
		$(if $(ALL),--all,)

inspect-list:
	@cd src && PYTHONPATH=. uv run python evals/inspect_datasets.py --list

# Linting
lint:
	@echo "Running ruff linter..."
	uv run ruff check src tests

lint-fix:
	@echo "Running ruff linter with auto-fix..."
	uv run ruff check --fix src tests

format:
	@echo "Formatting code with ruff..."
	uv run ruff format src tests

format-check:
	@echo "Checking code formatting..."
	uv run ruff format --check src tests

check: lint format-check test
	@echo ""
	@echo "✓ All checks passed!"

# Cleanup
clean:
	@echo "Cleaning up..."
	rm -rf __pycache__ .pytest_cache .coverage htmlcov
	rm -rf src/**/__pycache__ tests/__pycache__
	rm -rf *.egg-info src/**/*.egg-info
	rm -rf .ruff_cache
	@echo "Cleanup complete"
