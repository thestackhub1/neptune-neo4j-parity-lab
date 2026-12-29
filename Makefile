# Neptune vs Neo4j parity lab. Run `make help` for the targets.
# Add PROFILE=neptune-local to also run the Floci Neptune emulator and the neptune-local backend.
SHELL := /bin/bash
UV ?= uv
UV_RUN := $(UV) run --locked
COMPOSE ?= docker compose
PROFILE ?=

NEPTUNE_IMAGE := parity-lab/neptune-gremlin:3.8.1
REPORT_STEM := parity-report
PIVOT_STEM := pivot-probe
ifeq ($(PROFILE),neptune-local)
export PARITY_BACKENDS := neo4j,neo4j-opencypher,gremlin,neptune-local
REPORT_STEM := parity-report-neptune-local
PIVOT_STEM := pivot-probe-neptune-local
endif
PROFILE_ARGS := $(if $(PROFILE),--profile $(PROFILE))
# Coverage gates (percent). The full suite needs the stack; the unit gate runs anywhere.
UNIT_COV_MIN ?= 78
COV_MIN ?= 88
TRIVY_SEVERITY ?= HIGH,CRITICAL
TRIVY_IMAGE_FLAGS := --quiet --scanners vuln --ignore-unfixed --severity $(TRIVY_SEVERITY) --format table
PIP_AUDIT_VERSION := 2.10.1

.DEFAULT_GOAL := help
.PHONY: help env up down reset seed check backends lint fmt unit integration test report pivot audit-verify serve all neptune-image \
	config api-smoke e2e image api-up api-down audit-deps sbom scan-images secrets-scan pre-commit

help: ## List the targets
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-14s %s\n", $$1, $$2}'

env: ## Create .env with random local secrets (once)
	@python3 scripts/init_env.py

neptune-image: ## Build the Gremlin Server image Floci runs for each Neptune cluster
	docker build -q -t $(NEPTUNE_IMAGE) -f deploy/floci/Dockerfile.gremlin deploy/floci

up: env ## Start the stack and wait until healthy (PROFILE=neptune-local adds Floci and creates the cluster)
ifeq ($(PROFILE),neptune-local)
	$(MAKE) neptune-image
endif
	$(COMPOSE) $(PROFILE_ARGS) up -d --wait
ifeq ($(PROFILE),neptune-local)
	$(UV_RUN) parity neptune-local up
endif

down: ## Stop the stack, including any Floci Neptune cluster (keeps the Neo4j volume)
	-@$(COMPOSE) --profile neptune-local ps --status running --services 2>/dev/null | grep -qx floci && $(UV_RUN) parity neptune-local down || true
	$(COMPOSE) --profile neptune-local --profile api down

reset: ## Stop the stack and delete its volumes
	-@$(COMPOSE) --profile neptune-local ps --status running --services 2>/dev/null | grep -qx floci && $(UV_RUN) parity neptune-local down || true
	$(COMPOSE) --profile neptune-local --profile api down -v

seed: ## Load the synthetic graph into every enabled backend
	$(UV_RUN) parity seed

check: ## Classify every question against Neptune openCypher limits
	$(UV_RUN) parity check

backends: ## List the registered backends and which are enabled
	$(UV_RUN) parity backends

lint: ## Lint, format check and strict types
	$(UV_RUN) ruff check .
	$(UV_RUN) ruff format --check .
	$(UV_RUN) mypy

fmt: ## Format and auto-fix
	$(UV_RUN) ruff format .
	$(UV_RUN) ruff check --fix .

unit: ## Unit and offline contract tests (no Docker), with a coverage gate
	$(UV_RUN) pytest -m "not integration" --cov-fail-under=$(UNIT_COV_MIN)

integration: ## Integration and live contract tests (needs make up and make seed)
	$(UV_RUN) pytest -m integration

test: ## All tests (needs make up and make seed), with a coverage gate
	$(UV_RUN) pytest --cov-fail-under=$(COV_MIN) --cov-report=xml

report: ## Run the parity matrix and write results/$(REPORT_STEM).{json,md}
	$(UV_RUN) parity report --stem $(REPORT_STEM)

pivot: ## Run the retrieval-pivot probe (raw leak vs. after the access layer) and write results/$(PIVOT_STEM).json
	$(UV_RUN) parity pivot --stem $(PIVOT_STEM)

audit-verify: ## Check the audit log hash chain
	$(UV_RUN) parity audit-verify

serve: ## Serve the HTTP API on 127.0.0.1:8090
	$(UV_RUN) parity serve

config: ## Print the effective settings (secrets masked)
	$(UV_RUN) parity config

api-smoke: ## Check a running API (make serve or make api-up): allowed user, user with no groups, no token
	$(UV_RUN) parity api-smoke --url $(or $(API_URL),http://127.0.0.1:8090)

e2e: ## The whole flow on a fresh stack: env, up, seed, lint, test, report, pivot, audit-verify, API smoke, down
	PROFILE=$(PROFILE) bash scripts/e2e.sh

image: ## Build the API container image
	$(COMPOSE) --profile api build api

api-up: env ## Run the API as a container (after its dependencies are healthy) on 127.0.0.1:28090
	$(COMPOSE) --profile api up -d --build --wait

api-down: ## Stop the API container
	$(COMPOSE) --profile api stop api

audit-deps: ## Check locked Python dependencies for known vulnerabilities (pip-audit)
	@mkdir -p var
	$(UV) export --frozen --format requirements-txt --no-emit-project --quiet -o var/requirements.lock.txt
	uvx pip-audit==$(PIP_AUDIT_VERSION) --disable-pip --require-hashes --progress-spinner off -r var/requirements.lock.txt

sbom: ## Write a CycloneDX SBOM of the project to var/sbom.cdx.json (needs syft)
	@mkdir -p var
	syft dir:. --exclude ./.venv --exclude ./var -o cyclonedx-json=var/sbom.cdx.json -q
	@echo "wrote var/sbom.cdx.json"

scan-images: ## Report upstream image CVEs and fail on fixable HIGH or CRITICAL API image findings (needs trivy)
	@for img in $$(grep -hoE 'image: [^ ]+@sha256:[a-f0-9]+' docker-compose.yml | cut -d' ' -f2); do \
	  echo "== $$img"; trivy image $(TRIVY_IMAGE_FLAGS) --exit-code 0 "$$img" || exit $$?; \
	done
	@echo "== parity-lab/api:local"
	trivy image $(TRIVY_IMAGE_FLAGS) --exit-code 1 parity-lab/api:local

secrets-scan: ## Scan git history plus staged and unstaged changes for secrets (needs gitleaks; .env is gitignored)
	gitleaks git --redact --no-banner .
	gitleaks git --redact --no-banner --staged .
	gitleaks git --redact --no-banner --pre-commit .

pre-commit: ## Run every pre-commit hook on all files
	uvx pre-commit run --all-files

all: up seed lint test report pivot audit-verify ## Everything, from a stopped stack to a fresh report
