.PHONY: help install test lint typecheck run run-dashboard run-demo clean db-up db-down db-migrate

help:
	@echo "SwanET - Precision Irrigation Intelligence Engine"
	@echo ""
	@echo "Commands:"
	@echo "  make install        - Install dependencies"
	@echo "  make test           - Run tests with coverage"
	@echo "  make lint           - Run ruff linter"
	@echo "  make typecheck      - Run mypy type checker"
	@echo "  make run            - Run API server"
	@echo "  make run-dashboard  - Run Streamlit dashboard"
	@echo "  make run-demo       - Run end-to-end demo"
	@echo "  make db-up          - Start PostgreSQL + TimescaleDB"
	@echo "  make db-down        - Stop database"
	@echo "  make db-migrate     - Run Alembic migrations"
	@echo "  make clean          - Clean build artifacts"

install:
	pip install -e ".[dev,dashboard]"

test:
	pytest

lint:
	ruff check src tests
	ruff format --check src tests

typecheck:
	mypy src

run:
	uvicorn swanet.api.main:app --host 0.0.0.0 --port 8000 --reload

run-dashboard:
	streamlit run src/swanet/dashboard/app.py

run-demo:
	python -m demo.demo

db-up:
	docker compose up -d db

db-down:
	docker compose down

db-migrate:
	alembic upgrade head

clean:
	rm -rf __pycache__ .pytest_cache .mypy_cache .coverage htmlcov dist build *.egg-info
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true


# Alerting & IoT
run-telegram-test:
	python -c "from swanet.alerts.telegram import TelegramNotifier; import asyncio; n=TelegramNotifier(token='test', chat_id='test'); print('Telegram notifier OK')"

run-mqtt-subscriber:
	python -m swanet.iot.mqtt

# Deployment helpers
render-deploy:
	@echo 'Push to main branch to trigger Render blueprint deploy'

streamlit-deploy:
	@echo 'Connect repo to share.streamlit.io and set secrets'
