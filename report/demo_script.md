# Demo video script (≤ 5 minutes)

The assignment asks the demo to show:
1. quality gates: pass vs quarantine;
2. plan and evaluation-criteria generation for all three cases;
3. a live work-schedule change recalculating the timeline.

This script covers all three, plus approval, governance and orchestration, in **about 4:45**.

## Before recording (2 minutes, off camera)
```bash
make setup                # once
make run-batch            # fresh state, plans at v1 only - the schedule changes happen LIVE in the video
make build-ui && make api # UI + API on http://localhost:8000
```
- Open http://localhost:8000 in a browser at 1440 px width. Set the sidebar **"Viewing as" → ld partner**.
- Keep a terminal open in the repo root for the last segment.
- Rehearse once, then do `make run-batch` again so every plan is back to v1.

---

## 0:00 – 0:20 · Intro (Pipeline run page)
> "This is SkillPath AI. It builds personalised, prerequisite-ordered training plans with evaluation criteria for
> three transitions: new-hire onboarding, internal promotion and short PoC assignments. It re-plans them
> automatically when someone's workload changes. The AI drafts; a named human approves."

## 0:20 – 0:50 · Batch run
**Action:** click **Run pipeline**.
> "One click runs all seven stages: ingestion, quality gates, storage, the feature store, planning, a fairness
> audit and schedule events. Each stage is timed and logged. The manifest pins the git commit, the versions of
> the rules, features and access policy, and a hash of every input file. That's the reproducibility record. Drift
> monitoring compares each run with the last one."

## 0:50 – 1:35 · Quality gates: pass vs quarantine
**Action:** open **Quality gates**; REC-4004 is selected.
> "24 records came in: 21 passed and 3 were quarantined. Record 4004 was deliberately broken. It has a missing JD
> version, an out-of-range skill level, negative experience, two interviewers who disagree 5 versus 1, and Week-1
> notes dated before the joining date. It's routed to the L&D review queue. Its Aadhaar, PAN, phone and email were
> masked, so raw personal data is never stored, even in quarantine. Every record keeps the hash of its source file."

**Action:** click a passed record, e.g. REC-5006, which has a **W** flag.
> "Warnings pass with a documented fallback. This person has no HRMS feed, so the plan assumes a conservative
> 2 hours a week, and the manager is asked to confirm."

## 1:35 – 2:35 · Plans and evaluation criteria for all three cases
**Action:** **Plans & evaluation** → **E1001** (new hire).
> "Case 1 is a new data engineer. The gaps come from the JD, and also from what nobody wrote down: the Week-1 notes
> and the KT document say she'll own a legacy SSIS job and join the on-call rota. Here are those *unsaid*
> requirements, each quoted with its source line. The plan respects prerequisites and her approved leave over
> Christmas. Every module has a hands-on task, a versioned rubric, a pass threshold and a named reviewer."

**Action:** click **E2002** (promotion).
> "Case 2 is a senior engineer aiming for Tech Lead: stakeholder management, mentoring and planning. His record
> deliberately contains future promotion outcomes. The leakage guard blocks them, and you'll see that in the feature
> store."

**Action:** click **E3003** (PoC).
> "Case 3 is a Java developer moved onto a Bedrock and RAG proof of concept, with a deadline of 12 February. The plan
> is on track."

## 2:35 – 3:35 · Live schedule change
**Action:** **Schedule change** → **E1001**. The form is pre-filled: release crunch, 14–27 Dec, 1.5 h/week. Click **Apply event & recalculate**.
> "Now a release crunch drops her study time from 6 to 1.5 hours a week for two weeks. The event goes to the same
> webhook an HRMS or Jira integration would call. The plan is recalculated in milliseconds. The module
> order and prerequisites are unchanged and only the dates move. The final checkpoint slips 8 days, the change is
> saved as version 2 with a full diff, and it goes back to the manager for approval."

**Action:** **E3003** → the form is pre-filled with a deadline shift to 8 Jan. Click **Apply**.
> "If the client pulls the PoC demo forward to 8 January, the plan becomes **at risk**. The system doesn't silently
> drop modules or overload anyone. It tells the PoC manager the options: 8 hours a week, or deferring the API-design
> module."

## 3:35 – 4:05 · Human approval with access control
**Action:** **Plans & evaluation** → E1001 → scroll to **Human approval**.
> "As the L&D partner I can't approve. Only the designated approver role can."

**Action:** switch **Viewing as → reporting manager**, then approve version 2 with approver id MGR-21.
> "As the reporting manager I approve. The decision is recorded with role, id and comment. The API enforces the same
> rule, so 403 for the wrong role."

## 4:05 – 4:30 · Governance and features
**Action:** **Role-based view** (E2002): reporting manager vs promotion committee side by side.
> "This is DPDP purpose limitation in practice. The same record looks different by role: committee notes are only for
> the committee, calendars are busy/free only, and identity data is for the DPO only."

**Action:** **Feature store** (E2002).
> "One function feeds both the offline and the online feature store, with zero skew. Here the leakage guard has
> blocked the future outcome labels. And the fairness audit proves that shift pattern or leave never changes anyone's
> scores, only their dates."

## 4:30 – 4:45 · Orchestration and close (terminal)
**Action:** in the terminal, run `make metrics`, or show `make dvc` printing "Data and pipelines are up to date".
> "The same stages run as a Prefect flow and as a DVC pipeline that re-runs only what changed, and 70 automated tests
> cover it. The report has the architecture and all the evidence. Thank you."

---
**Fallbacks:**
- If something misbehaves live, run `make run` (that replays all sample events) and walk through the
  **Schedule change** page history instead.
- If you need to cut time, the screenshots in `report/screenshots/` match each segment.
