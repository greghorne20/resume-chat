# Task runner for resume.greghorne.dev. Each target wraps a `uv run` command.
# CI (.github/workflows/ci.yml) runs the same steps as `make check`.

PORT  ?= 8000
IMAGE ?= resume-chat

.DEFAULT_GOAL := help
.PHONY: help setup run check fmt fmt-check lint types test docker

help:  ## Show this help
	@grep -E '^[a-z-]+:.*?## ' $(MAKEFILE_LIST) \
		| awk 'BEGIN {FS = ":.*?## "} {printf "  \033[1m%-10s\033[0m %s\n", $$1, $$2}'
	@echo
	@echo "Variables:  PORT=$(PORT)  IMAGE=$(IMAGE)"

setup:  ## Create .venv and install dependencies, including dev tools
	uv sync

run:  ## Run the app locally with reload (needs ANTHROPIC_API_KEY)
	uv run uvicorn app.main:create_app --factory --reload --port $(PORT)

check: fmt-check lint types test  ## Format check, lint, type-check, and test; run before committing

fmt:  ## Format with ruff
	uv run ruff format .

fmt-check:  ## Fail if any file needs formatting
	uv run ruff format --check .

lint:  ## Lint with ruff
	uv run ruff check .

types:  ## Type-check with ty (every rule an error)
	uv run ty check --error-on-warning

test:  ## Run tests against the fake Anthropic API (no key needed)
	uv run pytest -q

# A dummy key lets the app start; /health never calls the model.
docker:  ## Build the image and check that /health responds
	docker build -t $(IMAGE) .
	@docker rm -f $(IMAGE)-check >/dev/null 2>&1 || true
	docker run -d --rm -p 8080:8000 -e ANTHROPIC_API_KEY=dummy --name $(IMAGE)-check $(IMAGE) >/dev/null
	@ok=; for i in 1 2 3 4 5 6 7 8 9 10; do \
		if curl -fs localhost:8080/health; then ok=1; echo; break; fi; sleep 1; \
	done; docker stop $(IMAGE)-check >/dev/null; [ -n "$$ok" ] || { echo "/health did not respond"; exit 1; }
