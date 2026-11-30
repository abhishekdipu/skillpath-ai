# SkillPath AI — backend

Python package `skillpath`: the data & feature pipeline (ingestion → quality gates → storage → feature store →
planning → fairness audit → schedule events), its orchestrators (plain, Prefect, DVC) and the FastAPI service.

Run commands from the **repo root** with `make` (see the root README), or from here with `uv run skillpath …`.
Paths are resolved from the repo root (`SKILLPATH_ROOT` overrides it).
