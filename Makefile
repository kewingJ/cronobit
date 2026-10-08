# Cronobit — common tasks. Compatible with GNU Make 3.81 (macOS default): one shell per line,
# no .ONESHELL and no Make 4 functions.

COMPOSE := docker compose
COMPOSE_DEV := docker compose -f docker-compose.yml -f docker-compose.dev.yml
# Ignore a VIRTUAL_ENV inherited from the shell (pyenv, etc.) so uv uses backend/.venv.
UV := env -u VIRTUAL_ENV uv run
PNPM := corepack pnpm
# extension-build does not need these, but compose interpolates the whole file.
TOOLS_ENV := POSTGRES_PASSWORD=$${POSTGRES_PASSWORD:-unused} JWT_SECRET=$${JWT_SECRET:-unused}

.PHONY: help install dev dev-down up down logs ext test test-backend test-frontend lint \
	lint-backend lint-frontend format migrate makemigration admin openapi e2e e2e-down

help: ## Muestra esta ayuda
	@grep -E '^[a-z0-9-]+:.*## ' Makefile | awk 'BEGIN {FS = ":.*## "} {printf "  %-16s %s\n", $$1, $$2}'

install: ## Instala dependencias locales (pnpm + uv)
	$(PNPM) install
	cd backend && env -u VIRTUAL_ENV uv sync

dev: ## Levanta db + api + worker con recarga (api en :8000, db en :54320)
	$(COMPOSE_DEV) up -d --build db api worker
	@echo "API: http://localhost:8000/api/v1/docs  ·  Web: make install && corepack pnpm --filter @cronobit/web dev"

dev-down: ## Detiene el entorno de desarrollo
	$(COMPOSE_DEV) down

up: ## Levanta todo el stack (como en producción)
	$(COMPOSE) up -d --build

down: ## Detiene el stack
	$(COMPOSE) down

logs: ## Sigue los logs de todos los servicios
	$(COMPOSE) logs -f --tail=100

ext: ## Compila la extensión en ./dist-extension (dentro de Docker)
	mkdir -p dist-extension
	$(TOOLS_ENV) HOST_UID=$$(id -u) HOST_GID=$$(id -g) $(COMPOSE) --profile tools run --rm --build extension-build

test: test-backend test-frontend ## Corre todos los tests

test-backend: ## Tests del backend (pytest + Postgres en contenedor)
	cd backend && $(UV) pytest

test-frontend: ## Tests de frontend (vitest)
	$(PNPM) test

e2e: ## Pruebas e2e con Playwright (stack aparte en :8091; no toca tus datos)
	./scripts/e2e.sh

e2e-down: ## Detiene el stack de e2e y borra sus datos
	./scripts/e2e.sh down

lint: lint-backend lint-frontend ## ruff, mypy, eslint, prettier y tsc

lint-backend:
	cd backend && $(UV) ruff check . && $(UV) ruff format --check . && $(UV) mypy

lint-frontend:
	$(PNPM) lint && $(PNPM) format:check

format: ## Formatea el código (ruff + prettier)
	cd backend && $(UV) ruff check --fix . && $(UV) ruff format .
	$(PNPM) format

migrate: ## Aplica las migraciones pendientes
	$(COMPOSE) exec api alembic upgrade head

makemigration: ## Crea una migración: make makemigration m="descripcion"
	@test -n "$(m)" || (echo "Uso: make makemigration m=\"descripcion\"" && exit 1)
	$(COMPOSE_DEV) exec api alembic revision --autogenerate -m "$(m)"

admin: ## Crea el administrador inicial (interactivo)
	$(COMPOSE) exec api python -m scripts.create_admin

openapi: ## Exporta el OpenAPI y regenera los tipos de packages/shared
	cd backend && $(UV) python -m scripts.export_openapi > ../packages/shared/openapi.json
	$(PNPM) --filter @cronobit/shared gen:api
