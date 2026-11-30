#!/usr/bin/env bash
# 5-minute demo walkthrough. Run from the repo root:  make demo
set -euo pipefail
step() { printf '\n\033[1;36m== %s ==\033[0m\n' "$1"; read -r -p "(enter to continue) " _ || true; }

step "1. Batch run: ingestion -> quality gates -> storage -> features -> plans"
uv run --project backend skillpath run

step "2. Quality gates: Case 4 quarantined (reasons)"
python3 -c "import json;d=json.load(open('runtime/lake/quarantine/REC-4004.json'));[print(f\"{i['severity']:8} {i['check']:18} {i['detail']}\") for i in d['issues']]"

step "3. Plans v1 for the three tracks"
for f in runtime/outputs/plans/*_v1.md; do sed -n '1,22p' "$f"; echo; done

step "4. RBAC: the same profile seen by a reporting manager vs the promotion committee"
uv run --project backend skillpath view E2002 --as-role reporting_manager
uv run --project backend skillpath view E2002 --as-role promotion_committee

step "5. Live schedule change: 2-week release crunch for the new hire (6 -> 1.5 h/week)"
uv run --project backend skillpath event data/synthetic/events/EVT-001_release_crunch_E1001.json

step "6. PoC deadline pulled forward -> AT_RISK, options for the PoC manager"
uv run --project backend skillpath event data/synthetic/events/EVT-003_poc_deadline_shift_E3003.json

step "7. Promotion candidate on client travel"
uv run --project backend skillpath event data/synthetic/events/EVT-002_client_travel_E2002.json

step "8. Human-in-the-loop approval of the rescheduled onboarding plan"
uv run --project backend skillpath approve E1001 --version 2 --approver MGR-21 --comment "Agreed, crunch is real"

step "9. Tests: quarantine, leakage, skew, fairness, prerequisites"
(cd backend && uv run pytest -q)
