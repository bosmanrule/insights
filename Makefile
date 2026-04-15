.PHONY: install lint test eval run smoke clean

install:
	python -m pip install --upgrade pip
	pip install -e ".[dev]"

lint:
	ruff check src app tests

fmt:
	ruff check --fix src app tests
	ruff format src app tests

test:
	pytest -m "not integration" --cov=src --cov-report=term-missing

eval:
	python -m src.evals.run_eval

run:
	streamlit run app/main.py

smoke:
	python scripts/smoke_test.py

clean:
	find . -name "__pycache__" -type d -exec rm -rf {} +
	rm -rf .pytest_cache .mypy_cache .ruff_cache .coverage htmlcov dist build *.egg-info
