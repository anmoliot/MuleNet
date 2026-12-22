UV ?= uv
NPM ?= npm
PYTHON ?= $(UV) run --frozen --all-groups python
DATASET ?=
RUN_ID ?= repro-v1
EPOCHS ?= 30
ALLOW_SYNTHETIC ?= 0
SYNTHETIC_FLAG = $(if $(filter 1,$(ALLOW_SYNTHETIC)),--allow-synthetic,)
JAVA_TEST_FLAGS ?=
DOCKER ?= docker
COMPOSE_FLAGS ?=
BENCH_OUT ?= reports/runs/$(RUN_ID)/latency-pipeline.json
DEMO_EPOCHS ?= 2
DEMO_PORT ?=
DEMO_BROWSER ?= 0
DEMO_FLAGS = $(if $(DEMO_PORT),--port "$(DEMO_PORT)",) $(if $(filter 1,$(DEMO_BROWSER)),--browser,)
MULENET_TEST_MODEL_DIR ?= $(abspath artifacts/$(RUN_ID)-sim-temporal)
MULENET_ML_TEST_IMAGE ?= mulenet/ml:test-$(RUN_ID)

.NOTPARALLEL:
.PHONY: setup data train eval bench test test-java test-python ml-test-image lint lint-python lint-frontend up down demo demo-verify demo-down eval-smoke report security

bench test-java: export MULENET_TEST_MODEL_DIR := $(MULENET_TEST_MODEL_DIR)
bench test-java: export MULENET_ML_TEST_IMAGE := $(MULENET_ML_TEST_IMAGE)
bench test-java: ml-test-image

ml-test-image:
	$(DOCKER) build -f ml_service/Dockerfile -t "$(MULENET_ML_TEST_IMAGE)" .
	$(PYTHON) scripts/verify_ml_image.py $(JAVA_TEST_FLAGS) --image "$(MULENET_ML_TEST_IMAGE)" --out "reports/runs/$(RUN_ID)/ml-image.json"

bench:
	$(PYTHON) scripts/bench_pipeline.py $(SYNTHETIC_FLAG) $(JAVA_TEST_FLAGS) --out "$(BENCH_OUT)"

test: test-python test-java

test-java:
	$(PYTHON) scripts/record_maven_tests.py $(JAVA_TEST_FLAGS)

data train eval:
	$(PYTHON) scripts/reproduce.py $@ --dataset "$(DATASET)" --run-id "$(RUN_ID)" --epochs "$(EPOCHS)" $(SYNTHETIC_FLAG)

setup:
	$(UV) sync --frozen --all-groups
	$(NPM) --prefix frontend ci --ignore-scripts --no-audit --no-fund

test-python:
	$(PYTHON) scripts/record_tests.py --phase security-python --coverage

lint-python:
	$(PYTHON) -m ruff check ml_service scripts
	$(PYTHON) -m ruff format --check ml_service scripts
	$(PYTHON) -m mypy
	$(PYTHON) scripts/check_unsafe_paths.py
	$(PYTHON) scripts/check_repo_hygiene.py
	$(PYTHON) scripts/render_readme_metrics.py --check

lint: lint-python lint-frontend

lint-frontend:
	$(NPM) --prefix frontend run lint

up:
	OS_PATCH_EPOCH=$$(date -u +%F) $(DOCKER) compose $(COMPOSE_FLAGS) up --detach --build --wait

down:
	$(DOCKER) compose $(COMPOSE_FLAGS) down

# Invoking the dedicated demo target is an explicit synthetic-data operation.
demo: setup
	$(PYTHON) scripts/demo.py up --allow-synthetic --run-id "$(RUN_ID)" --epochs "$(DEMO_EPOCHS)" $(DEMO_FLAGS)

demo-verify:
	$(PYTHON) scripts/demo.py verify --allow-synthetic --run-id "$(RUN_ID)" --epochs "$(DEMO_EPOCHS)" $(DEMO_FLAGS)

demo-down:
	$(PYTHON) scripts/demo.py down --run-id "$(RUN_ID)"

eval-smoke:
	$(PYTHON) scripts/eval_smoke.py --allow-synthetic

report:
	$(PYTHON) scripts/aggregate_reports.py
	$(PYTHON) scripts/render_readme_metrics.py

security:
	$(PYTHON) scripts/security_gate.py
