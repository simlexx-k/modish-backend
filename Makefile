# Modish Mix Store Backend - Development Makefile

.PHONY: help install test lint format clean up down logs

help: ## Show this help message
	@echo "Modish Mix Store Backend - Development Commands"
	@echo "=============================================="
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

install: ## Install Python dependencies
	pip install -r requirements.txt

install-dev: ## Install development dependencies
	pip install -r requirements.txt
	pip install -e .

test: test-unit test-integration test-api
test-unit:
	python -m pytest tests/unit -v --tb=short
test-integration:
	python -m pytest tests/integration -v --tb=short
test-api:
	python -m pytest tests/api -v --tb=short
test-all:
	python -m pytest tests -v --tb=short
test-coverage:
	python -m pytest --cov=app --cov-report=html --cov-report=term-missing
test-performance:
	python -m pytest tests/performance -v --tb=short
test-security:
	python -m pytest tests/unit/test_security.py -v --tb=short
test-fast:
	python -m pytest tests -v --tb=short -x --maxfail=1
test-debug:
	python -m pytest tests -v --tb=long -s
install-test-deps:
	pip install -r requirements-test.txt
clean-test:
	rm -rf .pytest_cache htmlcov .coverage
	rm -rf tests/__pycache__ tests/*/__pycache__
	rm -rf tests/*/*.pyc

test-cov: ## Run tests with coverage
	pytest --cov=app --cov-report=html

lint: ## Run linting
	flake8 app/ tests/
	black --check app/ tests/
	isort --check-only app/ tests/

format: ## Format code
	black app/ tests/
	isort app/ tests/

clean: ## Clean up Python cache files
	find . -type f -name "*.pyc" -delete
	find . -type d -name "__pycache__" -delete
	find . -type d -name "*.egg-info" -exec rm -rf {} +
	rm -rf .pytest_cache/
	rm -rf htmlcov/
	rm -rf .coverage

up: ## Start development services
	docker-compose up -d

down: ## Stop development services
	docker-compose down

logs: ## Show service logs
	docker-compose logs -f

logs-postgres: ## Show PostgreSQL logs
	docker-compose logs -f postgres

logs-redis: ## Show Redis logs
	docker-compose logs -f redis

logs-elasticsearch: ## Show Elasticsearch logs
	docker-compose logs -f elasticsearch

logs-minio: ## Show MinIO logs
	docker-compose logs -f minio

db-reset: ## Reset database (WARNING: This will delete all data)
	docker-compose down -v
	docker-compose up -d postgres
	sleep 10
	docker-compose exec postgres psql -U postgres -d modish_mix -f /docker-entrypoint-initdb.d/init.sql

db-migrate: ## Run database migrations
	alembic upgrade head

db-revision: ## Create new migration
	@read -p "Enter migration message: " message; \
	alembic revision --autogenerate -m "$$message"

run: ## Run the FastAPI application
	uvicorn app.main:app --reload --host 0.0.0.0 --port 8005

run-docker: ## Run the FastAPI application in Docker
	docker-compose up app

run-all: ## Run all services in Docker
	docker-compose up

run-prod: ## Run the FastAPI application in production mode
	uvicorn app.main:app --host 0.0.0.0 --port 8005

build: ## Build the Docker image
	docker-compose build app

shell: ## Open Python shell with app context
	python -c "from app.main import app; print('App loaded successfully')"

shell-docker: ## Open a shell in the Docker container
	docker-compose exec app bash

check: ## Run all checks (lint, test, format)
	@echo "Running all checks..."
	@make lint
	@make test
	@echo "All checks completed!"

setup: ## Complete development setup
	@echo "Setting up development environment..."
	@make install
	@make up
	@echo "Waiting for services to start..."
	@sleep 15
	@echo "Development environment ready!"
	@echo "Run 'make run' to start the application"
	@echo "Access the API at http://localhost:8005/docs"

status: ## Show service status
	docker-compose ps

health: ## Check service health
	@echo "Checking service health..."
	@curl -s http://localhost:8005/health | jq . || echo "API not responding"
	@curl -s http://localhost:5432 > /dev/null && echo "PostgreSQL: OK" || echo "PostgreSQL: Not responding"
	@curl -s http://localhost:6379 > /dev/null && echo "Redis: OK" || echo "Redis: Not responding"
	@curl -s http://localhost:9200 > /dev/null && echo "Elasticsearch: OK" || echo "Elasticsearch: Not responding"
	@curl -s http://localhost:9000 > /dev/null && echo "MinIO: OK" || echo "MinIO: Not responding"

seed-demo: ## Seed demo categories and products (Docker)
	docker-compose exec app python scripts/seed_demo_data.py || true
