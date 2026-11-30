# Data quality & governance

## Quality gates (stage 2: `pipeline/s2_quality_gates/`)

![Quality-gate routing](../report/diagrams/04_quality_gate_routing.svg)

Every Bronze record is validated before it can reach the feature pipeline:
- `checks.py` holds the pure checks;
- `gate.py` decides whether the record goes to Silver or quarantine;
- `silver.py` builds the masked, pseudonymised record.

| Check | Severity | Fallback / routing |
|---|---|---|
| Schema: types, levels 0–5, valid dates, experience ≥ 0 | CRITICAL | quarantine |
| Mandatory fields per track (`config/rules.yaml`) | CRITICAL | quarantine |
| JD version missing / unknown | CRITICAL | quarantine |
| JD version superseded | WARN | re-pinned to the current version; manager confirmation required |
| Unknown skill ids | WARN | ignored for scoring; taxonomy review |
| Sharp feedback conflict (rating spread ≥ 3 on one skill) | CRITICAL | L&D partner calibration queue |
| Temporal contradictions (joined after as-of date, Week-1 notes before joining, deadline ≤ start) | CRITICAL | quarantine |
| Missing HRMS schedule feed | WARN | conservative default of 2 h/week; manager asked to confirm |
| PII in free text | FIXED | masked: `[EMAIL_MASKED]` `[PHONE_MASKED]` `[AADHAAR_MASKED]` `[PAN_MASKED]` `[NAME_MASKED]` |
| Catalogue integrity (missing prerequisite, prerequisite cycle, rubric weights ≠ 1) | CRITICAL | **stage fails**, since every plan depends on the catalogue |

Severity semantics:
- **CRITICAL:** the record is quarantined and never reaches features or plans.
- **WARN:** the record passes with a documented fallback.
- **FIXED:** the problem was auto-remediated.

**Results on the synthetic data:** 24 records → **21 pass, 3 quarantined**. Each quarantined record fails for a different reason:

| Record | Critical issues | Why |
|---|---|---|
| REC-4004 | 6 | missing JD version, out-of-range level, negative experience, 5-vs-1 rating conflict, two temporal contradictions; PII masked |
| REC-5901 | 2 | unknown JD version v9, rating 6 |
| REC-5902 | 1 | assignment deadline before its start |

Quarantine files are masked as well, so **raw PII is never stored outside the vault**.

## Privacy controls
- **Masking order:**
  1. regex PII (email, phone, Aadhaar, PAN);
  2. the data principal's own name → `[NAME_MASKED]`;
  3. every other known person (HR staff directory `catalogue/people_directory.json` plus all employees in the batch) → `[PERSON_MASKED]`. Common words that also occur in names are never masked on their own.

  Unstructured text is parsed only *after* masking.
- **Pseudonymisation:** `employee_key = EK-` + sha256(salt : employee_id)[:10]. Direct identifiers go **only** to the OLTP `pii_vault`. Silver, OLAP, features and plans never contain names, emails, phones or employee ids; an integration test checks this.
- **RBAC** (`config/rbac.yaml`, `governance/rbac.py`). Each role gets an allow-list over these data classes:

| Role | identity PII | interview notes | appraisal / 360 | committee inputs | calendar |
|---|---|---|---|---|---|
| employee | – | – | – | – | own (full) |
| reporting_manager | – | – | ✓ | – | busy/free |
| hiring_manager | – | ✓ | – | – | busy/free |
| ld_partner | – | – | – | – | busy/free |
| sme_assessor | – | – | – | – | – |
| poc_manager | – | – | – | – | busy/free |
| promotion_committee | – | – | ✓ | ✓ | – |
| dpo | ✓ | – | – | – | – |

## DPDP Act 2023 mapping

| Principle | Control |
|---|---|
| Lawful basis | Legitimate use for employment purposes, plus a notice to employees describing L&D processing |
| Purpose limitation | Data used only for L&D plans; RBAC per role; promotion-committee inputs never feed features |
| Data minimisation | Silver keeps no direct identifiers; calendars shared as busy/free |
| Accuracy | Quality gates; a correction path through the L&D review queue |
| Storage limitation | Retention policy per layer; quarantine purged after review |
| Security safeguards | Vault separation, salted pseudonyms, masked quarantine, append-only audit log |
| Data-principal rights | The DPO role can access, correct or erase vault rows; erasure cascades through `employee_key` |
| Breach readiness | Audit log (`runtime/logs/audit.jsonl`) and run manifests identify affected records |

## API access control (`config/rbac.yaml` → `api_access`)
Every non-public endpoint requires a permission:
- the caller's role arrives in the `X-Role` header, plus `X-User` for self-scoped roles;
- an unknown or missing role gets **401**, and a role without the permission gets **403**;
- the UI has a **"Viewing as"** switcher in the sidebar.

| Permission | Roles |
|---|---|
| `pipeline.run` | ld_partner |
| `quality.read` (quarantine queue, run manifest) | ld_partner, dpo |
| `plans.read`, `employees.list` | all operational roles; **employee: own records only** |
| `insights.read` (features, extracted evidence) | ld_partner, reporting_manager, hiring_manager, promotion_committee |
| `events.submit` | ld_partner, reporting_manager, poc_manager |
| `approvals.submit` | reporting_manager, poc_manager, and **only the plan's `approval_required_from` role** (also enforced in the service layer, so the CLI follows the same rule) |
| `rbac.view_as` (governance demo) | ld_partner, dpo |

Public endpoints: `/api/health`, `/api/meta`, `/api/registry`, `/api/roles`.

**Limitations:**
- The role header is **demo-grade, not authentication**. Production would take the role from an SSO/OIDC token.
- Person masking is directory-based, so a person missing from the HR directory would not be caught. NER (Presidio) is the next step.
