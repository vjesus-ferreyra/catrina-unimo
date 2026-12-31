CONTAINER_ENGINE ?= podman
COMPOSE ?= $(CONTAINER_ENGINE) compose

.PHONY: help build-test test lint up down logs ps podman-up podman-down podman-status

help:
	@echo "Catrina TTS Backend — Comandos principales (ENGINE=$(CONTAINER_ENGINE))"
	@echo "  make test           Construye etapa de pruebas y ejecuta pytest en contenedor"
	@echo "  make lint           Ejecuta ruff check dentro del contenedor de pruebas"
	@echo "  make podman-up      Levanta db + tts + api en Podman nativo (sin plugin compose)"
	@echo "  make podman-down    Detiene los contenedores nativos de Podman"
	@echo "  make podman-status  Estado de los contenedores Podman"
	@echo "  make up             Levanta db + tts (Piper) + api con Compose"
	@echo "  make down           Detiene los servicios Compose"
	@echo "  make logs           Muestra logs en vivo de los contenedores"
	@echo "  make ps             Estado de los servicios Compose"

podman-up:
	bash scripts/podman-stack.sh up

podman-down:
	bash scripts/podman-stack.sh down

podman-status:
	bash scripts/podman-stack.sh status

build-test:
	$(CONTAINER_ENGINE) build --target test -t catrina-api:test .

test: build-test
	$(CONTAINER_ENGINE) run --rm catrina-api:test pytest -v

lint: build-test
	$(CONTAINER_ENGINE) run --rm catrina-api:test ruff check app tests

up:
	$(COMPOSE) up --build -d

down:
	$(COMPOSE) down

logs:
	$(COMPOSE) logs -f

ps:
	$(COMPOSE) ps
