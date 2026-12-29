# CourseCore developer & operator commands.  Run `make help` for the list.

SHELL := /bin/bash
COMPOSE := docker compose
COMPOSE_DEV := docker compose -f docker-compose.yml -f docker-compose.dev.yml
BACKEND := cd backend &&
FRONTEND := cd frontend &&

.DEFAULT_GOAL := help
.PHONY: help env up down restart logs ps build dev seed reset-demo migrate superuser shell \
        install install-backend install-frontend run-backend run-frontend run-worker \
        test test-backend test-frontend lint lint-backend lint-frontend fmt schema \
        e2e k8s-render clean

help: ## Show this help
	@grep -E '^[a-zA-Z0-9_-]+:.*?## ' $(MAKEFILE_LIST) | sort | \
	  awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[1m%-18s\033[0m %s\n", $$1, $$2}'

env: ## Create .env from .env.example (if missing)
	@test -f .env || (cp .env.example .env && echo "Created .env — review DJANGO_SECRET_KEY before deploying.")

# --- Docker stack ----------------------------------------------------------------------
up: env ## Build and start the full stack (http://localhost:8080)
	$(COMPOSE) up -d --build --wait
	@echo "CourseCore is running at http://localhost:$${HTTP_PORT:-8080}"

down: ## Stop the stack (keeps data volumes)
	$(COMPOSE) down

restart: ## Restart all services
	$(COMPOSE) restart

logs: ## Follow logs from every service
	$(COMPOSE) logs -f --tail=100

ps: ## Show service status
	$(COMPOSE) ps

build: ## Build production images
	$(COMPOSE) build

dev: env ## Start with hot reload (UI :5173, API :8000)
	$(COMPOSE_DEV) up --build

seed: ## Load demo data inside the running stack
	$(COMPOSE) exec backend python manage.py seed_demo --force

reset-demo: ## Wipe and reload demo data inside the running stack
	$(COMPOSE) exec backend python manage.py seed_demo --reset --force

migrate: ## Apply migrations inside the running stack
	$(COMPOSE) exec backend python manage.py migrate

superuser: ## Create an administrator account
	$(COMPOSE) exec backend python manage.py createsuperuser

shell: ## Django shell inside the running stack
	$(COMPOSE) exec backend python manage.py shell

# --- Local (no Docker) ----------------------------------------------------------------
install: install-backend install-frontend ## Install backend + frontend dependencies locally

install-backend:
	$(BACKEND) python -m pip install -r requirements/dev.txt

install-frontend:
	$(FRONTEND) npm ci --no-audit --no-fund

run-backend: ## Run Django locally on :8000 (needs Postgres; Redis optional)
	$(BACKEND) python manage.py migrate && python manage.py runserver 0.0.0.0:8000

run-worker: ## Run a Celery worker locally
	$(BACKEND) celery -A config worker --loglevel=info

run-frontend: ## Run Vite locally on :5173 (proxies /api to :8000)
	$(FRONTEND) npm run dev

# --- Quality ------------------------------------------------------------------------------
test: test-backend test-frontend ## Run every test suite

test-backend: ## Backend tests with coverage (needs Postgres, see DATABASE_URL)
	$(BACKEND) pytest --cov

test-frontend: ## Frontend unit tests
	$(FRONTEND) npm test

lint: lint-backend lint-frontend ## Lint everything

lint-backend:
	$(BACKEND) ruff check . && ruff format --check . && python manage.py makemigrations --check --dry-run

lint-frontend:
	$(FRONTEND) npm run lint && npm run typecheck

fmt: ## Auto-format backend code
	$(BACKEND) ruff format . && ruff check --fix .

schema: ## Export the OpenAPI schema to backend/openapi.yml
	$(BACKEND) python manage.py spectacular --file openapi.yml --validate

e2e: ## Browser smoke test against a running stack (BASE_URL=http://localhost:8080)
	python e2e/smoke_test.py

k8s-render: ## Render the production Kubernetes manifests
	@test -f k8s/overlays/production/secrets.env || cp k8s/overlays/production/secrets.env.example k8s/overlays/production/secrets.env
	kubectl kustomize k8s/overlays/production

clean: ## Remove build artefacts and caches
	rm -rf frontend/dist frontend/coverage backend/staticfiles backend/.pytest_cache backend/.ruff_cache backend/htmlcov backend/coverage.xml
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
