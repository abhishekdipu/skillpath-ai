# SkillPath AI - one entry point for everything. Run from the repo root.
#   make setup     install backend (uv, all extras) + frontend (npm) dependencies
#   make run       full pipeline + replay sample schedule events
#   make dev       API (:8000) + UI dev server (:5173) together
#   make test      backend tests
#   make demo      guided 5-minute walkthrough
BACKEND := uv run --project backend

.PHONY: help setup run run-batch flow dvc metrics api ui dev build-ui types test test-unit typecheck demo data samples diagrams screenshots report bundle clean

help:
	@grep -E '^[a-z-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN{FS=":.*?## "}{printf "  \033[36m%-11s\033[0m %s\n",$$1,$$2}'

setup: ## install backend + frontend dependencies
	cd backend && uv sync --all-extras
	cd frontend && npm install --no-audit --no-fund

run: ## full pipeline (fresh) + replay the sample schedule-change events
	$(BACKEND) skillpath run --with-events

run-batch: ## full pipeline (fresh), no events
	$(BACKEND) skillpath run

flow: ## same pipeline as a Prefect flow
	$(BACKEND) skillpath flow --with-events

dvc: ## DVC pipeline: re-run only stages whose data/code/config changed
	$(BACKEND) dvc repro

metrics: ## DVC-tracked fairness metrics
	$(BACKEND) dvc metrics show

api: ## FastAPI on http://localhost:8000 (docs at /docs; serves frontend/dist if built)
	$(BACKEND) skillpath-api

ui: ## React dev server on http://localhost:5173 (proxies /api to :8000)
	cd frontend && npm run dev

dev: ## API + UI dev server together (Ctrl-C stops both)
	@trap 'kill 0' INT TERM; $(BACKEND) skillpath-api & (cd frontend && npm run dev) & wait

build-ui: ## production build of the UI into frontend/dist
	cd frontend && npm run build

test: ## backend test suite (unit + integration)
	cd backend && uv run pytest -q

test-unit: ## fast unit tests only
	cd backend && uv run pytest -q tests/unit

types: ## regenerate frontend TS types from the backend OpenAPI schema (run after changing domain/models.py)
	$(BACKEND) python -c "import json; from skillpath.interfaces.api.app import app; print(json.dumps(app.openapi(), indent=1))" > frontend/openapi.json
	cd frontend && npx openapi-typescript openapi.json -o src/lib/api-types.ts

typecheck: ## frontend type-check
	cd frontend && npx tsc -b

demo: ## guided demo walkthrough
	bash scripts/demo.sh

data: ## regenerate the deterministic synthetic population (seed 42)
	$(BACKEND) python scripts/generate_synthetic.py

samples: ## copy curated evidence into report/sample_outputs/
	$(BACKEND) skillpath export-samples

diagrams: ## render report/diagrams/*.mmd to SVG (headless Chrome + Mermaid)
	python3 scripts/render_diagrams.py

screenshots: ## capture UI screenshots for the report (needs `make build-ui` + `make api` running)
	python3 scripts/capture_screenshots.py

report: ## build report/SkillPath_AI_Report.pdf from the real run artefacts (runs the pipeline first)
	$(BACKEND) skillpath run --with-events
	$(BACKEND) skillpath export-samples
	$(BACKEND) python report/build_report.py

bundle: ## build dist/skillpath-ai-submission.zip from HEAD and check the 8 MB limit
	bash scripts/bundle.sh

clean: ## delete all generated runtime state
	rm -rf runtime
