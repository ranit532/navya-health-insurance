# Common tasks. Nothing here touches AWS.
SHELL := /bin/bash
TF ?= $(shell [ -x /opt/homebrew/bin/terraform ] && echo /opt/homebrew/bin/terraform || echo terraform)
STACKS := $(wildcard infra/bootstrap infra/persistent infra/runtime)
TFLINT_IMAGE := ghcr.io/terraform-linters/tflint@sha256:65b9944a9274c4989492c1d79998c2801664bf8a55fddb4bd3a9e6d73a006ddc
SHELL_SCRIPTS := $(shell find scripts .githooks tests -type f \( -name '*.sh' -o -path '.githooks/*' \) 2>/dev/null)

.PHONY: help hooks data api web mock dev web-test web-sample evals evals-smoke promptfoo test lint py-lint sh-lint tf-fmt tf-validate tf-test tflint checkov trivy gitleaks gitleaks-history diagrams

help: ## list targets
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-18s %s\n", $$1, $$2}'

hooks: ## enable the repo git hooks for this clone
	git config core.hooksPath .githooks

data: ## generate the synthetic dataset into data/output (seed 42)
	uv run python -m data.generator --seed 42 --out data/output

api: ## run the API locally in MOCK mode on :8000 (no AWS)
	RUN_MODE=MOCK uv run uvicorn app.main:app --port 8000 --reload

web: ## run the React dev server on :5173
	cd frontend && npm run dev

mock: ## run everything locally with Docker Compose (MOCK, no AWS cost): web :8080, API :8000
	docker compose up --build

dev: ## run API (:8000) and web dev server (:5173) without Docker (MOCK, no AWS)
	@trap 'kill 0' INT TERM EXIT; \
	RUN_MODE=MOCK uv run uvicorn app.main:app --port 8000 & \
	(cd frontend && npm run dev) & \
	wait

web-test: ## frontend lint, typecheck, unit tests, build and Playwright e2e
	cd frontend && npm run lint && npm run typecheck && npm test && npm run build && npx playwright test

web-sample: ## rebuild the masked sample bundled for the stopped state
	uv run python frontend/scripts/make_sample.py

evals-smoke: ## small eval set with the target gate (used in CI)
	uv run python -m evals.run_evals --smoke --gate

evals: ## full eval set (300 golden, 100 extraction, 100 red-team, 100 triage)
	uv run python -m evals.run_evals

promptfoo: ## promptfoo black-box smoke (needs Node)
	uv run python -m evals.promptfoo.make_tests
	cd evals/promptfoo && PROMPTFOO_DISABLE_TELEMETRY=1 npx -y promptfoo@0.128.0 eval -c promptfooconfig.yaml --no-cache --no-share

test: ## python tests (guard hook, generators) + gitignore test + terraform tests
	uv run pytest -q
	bash tests/repo/test_gitignore.sh
	$(MAKE) tf-test

lint: py-lint sh-lint tf-fmt tf-validate tflint checkov trivy gitleaks ## every static check

py-lint: ## ruff + mypy
	uv run ruff check .
	uv run ruff format --check .
	uv run mypy .claude/hooks/guard.py docs/diagrams data app evals

sh-lint: ## shellcheck all scripts and hooks
	shellcheck $(SHELL_SCRIPTS)

tf-fmt: ## terraform fmt check
	$(TF) fmt -check -recursive infra

tf-validate: ## terraform validate every stack (no backend, no AWS)
	@for s in $(STACKS); do echo "validate $$s"; $(TF) -chdir=$$s init -backend=false -input=false >/dev/null && $(TF) -chdir=$$s validate -no-color || exit 1; done

tf-test: ## terraform test (mocked providers)
	@for s in $(STACKS); do [ -d $$s/tests ] || continue; echo "test $$s"; $(TF) -chdir=$$s init -backend=false -input=false >/dev/null && $(TF) -chdir=$$s test -no-color || exit 1; done

tflint: ## tflint (container pinned by digest)
	@mkdir -p $$HOME/.tflint.d
	@for s in $(STACKS); do echo "tflint $$s"; docker run --rm -e TFLINT_PLUGIN_DIR=/plugins -v $$HOME/.tflint.d:/plugins -v $(CURDIR):/data -w /data/$$s $(TFLINT_IMAGE) --config /data/.tflint.hcl --init >/dev/null && docker run --rm -e TFLINT_PLUGIN_DIR=/plugins -v $$HOME/.tflint.d:/plugins -v $(CURDIR):/data -w /data/$$s $(TFLINT_IMAGE) --config /data/.tflint.hcl --format compact || exit 1; done

checkov: ## checkov on infra
	uvx --python 3.12 checkov==3.4.15 -d infra --framework terraform --quiet --compact

trivy: ## trivy misconfiguration scan
	trivy config --exit-code 1 --severity HIGH,CRITICAL infra

gitleaks: ## gitleaks on the working tree
	gitleaks dir . --redact --no-banner

gitleaks-history: ## gitleaks on the full git history (end of each phase)
	gitleaks git . --redact --no-banner

diagrams: ## regenerate docs/diagrams/*.png and *.svg
	cd docs/diagrams && uv run --group diagrams python build.py && uv run --group diagrams python architecture.py
	node docs/diagrams/svg2png.mjs
