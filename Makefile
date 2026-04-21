PYTHON   := python3
PYTEST   := $(PYTHON) -m pytest
HERMES   := PYTHONPATH=. $(PYTHON) -m hermes.main

.PHONY: help install test test-cov run evolve leaderboard clean lint

help:
	@echo ""
	@echo "Hermes Linux Super Agent — Makefile targets"
	@echo "──────────────────────────────────────────"
	@echo "  make install      Install dependencies"
	@echo "  make test         Run all tests"
	@echo "  make test-cov     Run tests with coverage"
	@echo "  make run          Start interactive REPL"
	@echo "  make evolve       Print self-evolution report"
	@echo "  make leaderboard  Print skill usage stats"
	@echo "  make clean        Remove build artifacts"
	@echo ""

install:
	pip install -q psutil anthropic pytest pytest-cov

test:
	PYTHONPATH=. $(PYTEST) tests/ -v

test-cov:
	PYTHONPATH=. $(PYTEST) tests/ -v --cov=hermes --cov-report=term-missing

run:
	$(HERMES)

evolve:
	$(HERMES) --evolve

leaderboard:
	$(HERMES) --leaderboard

clean:
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -name "*.pyc" -delete 2>/dev/null || true
	rm -rf .pytest_cache dist build *.egg-info
	@echo "Clean done."

lint:
	$(PYTHON) -m py_compile hermes/**/*.py && echo "Syntax OK"
