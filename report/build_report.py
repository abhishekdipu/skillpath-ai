"""Build the Architecture & Pipeline Report (HTML -> PDF via headless Chrome).

Every number, table and example is read from the repository's real artefacts (sample outputs, run manifest,
config, Silver data, test suite), so the report cannot drift from the code.

    make report            # = make run && make samples && this script
Optional: report/author.json  {"name": "...", "id": "...", "section": "..."}   (else placeholders)
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from datetime import date
from html import escape
from pathlib import Path
from statistics import mean

import yaml
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "report"
SAMPLES = REPORT / "sample_outputs"
BUILD = REPORT / "build"
RUNTIME = ROOT / "runtime"
CHROME = os.environ.get("CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
OUT_PDF = REPORT / "SkillPath_AI_Report.pdf"
REPO_URL = "https://github.com/abhishekdipu/skillpath-ai"

SHOWCASE = {"REC-1001": "E1001", "REC-2002": "E2002", "REC-3003": "E3003"}
CASE_LABEL = {"REC-1001": "Case 1 · New hire → Data Engineer II", "REC-2002": "Case 2 · SDE-III → Tech Lead",
              "REC-3003": "Case 3 · Java developer → Bedrock/RAG PoC"}


# ---------------------------------------------------------------- helpers
def rj(p: Path):
    return json.loads(p.read_text())


def ry(p: Path):
    return yaml.safe_load(p.read_text())


def e(x) -> str:
    return escape(str(x))


def table(headers: list[str], rows: list[list], cls: str = "") -> str:
    th = "".join(f"<th>{h}</th>" for h in headers)
    trs = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<table class="{cls}"><thead><tr>{th}</tr></thead><tbody>{trs}</tbody></table>'


def code(text: str) -> str:
    return f"<pre>{e(text)}</pre>"


FIG = [0]


def fig(src: str, caption: str, width: str = "100%") -> str:
    FIG[0] += 1
    return (f'<figure><img src="{src}" style="width:{width}"/>'
            f'<figcaption>Figure {FIG[0]} — {caption}</figcaption></figure>')


def shot(name: str, caption: str, width: str = "100%", crop: int | None = None) -> str:
    """Compress a UI screenshot to JPEG (keeps the bundle small) and embed it."""
    src = REPORT / "screenshots" / f"{name}.png"
    (BUILD / "img").mkdir(parents=True, exist_ok=True)
    out = BUILD / "img" / f"{name}.jpg"
    im = Image.open(src).convert("RGB")
    if crop:
        im = im.crop((0, 0, im.width, min(im.height, crop)))
    im.thumbnail((1400, 10_000))
    im.save(out, "JPEG", quality=80, optimize=True)
    return fig(f"img/{name}.jpg", caption, width)


def badge(text: str, kind: str = "") -> str:
    return f'<span class="badge {kind}">{e(text)}</span>'


def sev(s: str) -> str:
    return badge(s, {"CRITICAL": "bad", "WARN": "warn", "FIXED": "info"}.get(s, ""))


# ---------------------------------------------------------------- data
def load() -> dict:
    d: dict = {}
    d["manifest"] = rj(SAMPLES / "run" / "manifest.json")
    d["log_lines"] = (SAMPLES / "run" / "pipeline.jsonl").read_text().splitlines()
    d["fair"] = rj(SAMPLES / "fairness_report.json")
    d["quar"] = {q["record_id"]: q for q in (rj(p) for p in sorted((SAMPLES / "quarantine").glob("*.json")))}
    plans = [rj(p) for p in sorted((SAMPLES / "plans").glob("*.json"))]
    d["plans"] = {(p["record_id"], p["version"]): p for p in plans}
    d["key"] = {p["record_id"]: p["employee_key"] for p in plans}
    d["diffs"] = {x["plan_id"].removeprefix("PLAN-"): x for x in (rj(p) for p in sorted((SAMPLES / "diffs").glob("*.json")))}
    d["rules"] = ry(ROOT / "config" / "rules.yaml")
    d["registry"] = ry(ROOT / "config" / "feature_registry.yaml")
    d["rbac"] = ry(ROOT / "config" / "rbac.yaml")
    d["dvc_lock"] = ry(ROOT / "dvc.lock")
    d["prefect"] = rj(REPORT / "prefect_run.json") if (REPORT / "prefect_run.json").exists() else None
    d["lift"] = {x["employee_key"]: x for x in (rj(p) for p in sorted((SAMPLES / "evaluations").glob("*.json")))} \
        if (SAMPLES / "evaluations").exists() else {}
    d["rubrics"] = {r["rubric_id"]: r for r in rj(ROOT / "data/synthetic/catalogue/rubrics.json")["rubrics"]}
    d["modules"] = rj(ROOT / "data/synthetic/catalogue/modules.json")
    d["skills"] = rj(ROOT / "data/synthetic/catalogue/skills.json")
    d["raw4"] = rj(ROOT / "data/synthetic/profiles/case4_malformed.json")
    silver = RUNTIME / "lake" / "silver"
    d["silver1"] = rj(silver / "profiles" / f"{d['key']['REC-1001']}.json")
    d["feat2"] = rj(silver / "features" / f"{d['key']['REC-2002']}.json")
    d["bronze1"] = rj(RUNTIME / "lake" / "bronze" / "profiles" / "case1_new_hire.json")
    audit = RUNTIME / "logs" / "audit.jsonl"
    d["audit"] = audit.read_text().splitlines() if audit.exists() else []
    d["n_profiles"] = len(list((ROOT / "data/synthetic/profiles").glob("*.json")))
    d["tests"] = count_tests()
    author = REPORT / "author.json"
    d["author"] = rj(author) if author.exists() else {"name": "[Student name]", "id": "[BITS ID]", "section": ""}
    return d


def count_tests() -> dict:
    out = {}
    for scope in ("tests/unit", "tests/integration"):
        r = subprocess.run(["uv", "run", "pytest", "--co", "-q", scope], cwd=ROOT / "backend",
                           capture_output=True, text=True)
        m = re.search(r"(\d+) tests? collected", r.stdout)
        out[scope.split("/")[1]] = int(m.group(1)) if m else 0
    return out


def stage(m: dict, name: str) -> dict:
    return next(s for s in m["stages"] if s["stage"] == name)


# ---------------------------------------------------------------- sections
def title_page(d: dict) -> str:
    m, a = d["manifest"], d["author"]
    return f"""
<section class="title">
  <div class="kicker">Architecting AI Systems · Assignment I (EC1)</div>
  <h1>SkillPath AI</h1>
  <div class="subtitle">End-to-End Data &amp; Feature Pipeline for an AI-Enabled L&amp;D Competency,
  Onboarding &amp; Career Progression System</div>
  <div class="subtitle2">Architecture &amp; Pipeline Report</div>
  <table class="meta">
    <tr><td>Submitted by</td><td>{e(a.get('name'))} &nbsp;·&nbsp; {e(a.get('id'))} {e(a.get('section', ''))}</td></tr>
    <tr><td>Date</td><td>{date.today().strftime('%d %B %Y')}</td></tr>
    <tr><td>Repository</td><td><a href="{REPO_URL}">{REPO_URL}</a></td></tr>
    <tr><td>Evidence run</td><td><code>{e(m['run_id'])}</code> · git <code>{e(m.get('git_commit'))}</code> ·
        rules <code>{e(m['versions']['rules'])}</code> · features <code>{e(m['versions']['features'])}</code> ·
        RBAC <code>{e(m['versions']['rbac'])}</code></td></tr>
  </table>
  <p class="note">All employee data in this report is synthetic. Employee keys (<code>EK-…</code>) are salted
  pseudonyms; names, emails and phone numbers never leave the restricted PII vault.</p>
</section>"""


def toc() -> str:
    items = ["Executive summary", "Problem framing &amp; CONOPS", "Architecture", "Data ingestion &amp; multi-layer storage",
             "Data quality, privacy &amp; governance", "Feature engineering &amp; feature store",
             "Plan, evaluation &amp; schedule engine", "Versioning, orchestration &amp; monitoring",
             "Tool choices &amp; trade-offs", "Testing &amp; verification", "Limitations &amp; future work",
             "Appendix — running the prototype"]
    lis = "".join(f'<li><a href="#s{i + 1}">{t}</a></li>' for i, t in enumerate(items))
    return f'<section class="toc"><h2>Contents</h2><ol>{lis}</ol></section>'


def s1_summary(d: dict) -> str:
    m = d["manifest"]
    gate = stage(m, "quality_gates")["result"]
    lat = [x["latency_ms"] for x in d["diffs"].values()]
    t = d["tests"]
    kpis = table(["Measure", "Result"], [
        ["Records ingested → passed / quarantined", f"{d['n_profiles']} profiles → <b>{len(gate['passed'])}</b> / <b>{len(gate['quarantined'])}</b>"],
        ["Training plans generated (all three tracks)", f"<b>{len(stage(m, 'plan_engine')['result'])}</b>, each with per-module evaluation criteria"],
        ["Schedule-change events → plan versions", f"<b>{len(d['diffs'])}</b> events, mean recalculation latency <b>{mean(lat):.1f} ms</b>"],
        ["Offline / online feature skew", f"<b>{sum(len(v) for v in stage(m, 'feature_store')['result']['skew_mismatches'].values())}</b> mismatches"],
        ["Fairness counterfactual invariance", f"pass rate <b>{d['fair']['counterfactual_pass_rate']}</b> over {d['fair']['employees_checked']} employees · {len(d['fair'].get('parity_alerts', []))} parity alerts"],
        ["Skill lift after training (sample evaluations)", f"<b>+{sum(x['lift_points'] for x in d['lift'].values())}</b> level points from {sum(x['modules_passed'] for x in d['lift'].values())} passed module evaluations"],
        ["Automated tests", f"<b>{t['unit'] + t['integration']}</b> ({t['unit']} unit, {t['integration']} integration incl. real API server)"],
    ])
    rubric = table(["Rubric component (weight)", "Where in this report", "Evidence in the repository"], [
        ["Problem formulation &amp; CONOPS (15%)", "§2", "<code>docs/conops.md</code>, <code>config/rbac.yaml</code>, PENDING_APPROVAL on every plan"],
        ["Data pipeline &amp; quality gates (30%)", "§3, §4, §5", "<code>pipeline/s1–s3</code>, <code>stores/</code>, quarantine samples, integration tests"],
        ["Feature store &amp; skew/leakage prevention (20%)", "§6", "<code>pipeline/s4_feature_store</code>, <code>s6_fairness_audit</code>, feature registry"],
        ["Plan, evaluation &amp; schedule engine (20%)", "§7", "<code>pipeline/s5_planning</code>, <code>s7_schedule_events</code>, plans v1/v2 + diffs"],
        ["Versioning, orchestration &amp; demo (15%)", "§8, §9, Appendix", "run manifests, Prefect flow, <code>dvc.yaml/lock</code>, web UI, demo script"],
    ])
    return f"""
<section id="s1"><h2>1. Executive summary</h2>
<p>SkillPath AI is a governed data and feature pipeline. It turns employee, role, learning-catalogue and
schedule data into <b>personalised, prerequisite-ordered training plans with objective post-training evaluation
criteria</b>. It covers three employee transitions: new-hire onboarding, internal promotion, and temporary
work-stack/PoC shifts. When an employee's workload changes, the plan is <b>re-scheduled automatically</b> and a
versioned timeline diff is recorded. The system <b>recommends and drafts; a named human approves</b>.</p>
<p>The prototype runs end to end:</p>
<ul>
  <li>an eight-stage pipeline (ingestion → quality gates → storage → feature store → planning → fairness audit → schedule events → post-training evaluation results);</li>
  <li>Bronze/Silver/Quarantine layers, plus OLAP, vector and OLTP stores;</li>
  <li>a FastAPI service exposing the batch, on-demand and event-driven run modes;</li>
  <li>a React UI for the demo;</li>
  <li>three orchestrators (a plain runner, Prefect and DVC) that all run the same stage registry.</li>
</ul>
<h3>Key results (from the evidence run)</h3>{kpis}
<h3>Rubric map</h3>{rubric}
</section>"""


def s2_conops(d: dict) -> str:
    personas = table(["Persona", "Uses the system to…", "Can see"], [
        ["Employee", "View own plan, timeline, evaluation tasks", "Own plan + own calendar"],
        ["Reporting / hiring manager", "Approve plans; sign off behavioural evaluations", "Plan; appraisal notes (reporting) / interview notes (hiring); calendar busy/free"],
        ["PoC manager", "Approve PoC plans; decide on AT_RISK options", "Plan; busy/free"],
        ["L&amp;D partner", "Work the quarantine queue; calibrate conflicting feedback; run the pipeline", "Plan; busy/free"],
        ["SME assessor", "Run hands-on evaluations against rubrics", "Plan only"],
        ["Promotion committee", "Read readiness evidence", "Plan, appraisals, committee inputs"],
        ["DPO", "Handle data-principal requests", "PII vault only"],
    ])
    sources = table(["Source", "Kind", "Tracks", "File(s) in the prototype"], [
        ["Job descriptions (versioned) &amp; skill matrices", "Structured", "Onboarding, promotion", "<code>roles/jds.json</code>, competency assessments"],
        ["HRMS leave &amp; shift logs", "Structured", "All", "<code>schedules/capacity*.json</code>"],
        ["Sprint / release / PoC calendars", "Structured (events)", "All", "<code>events/*.json</code>, <code>POST /api/events</code>"],
        ["Training modules, prerequisites, rubrics", "Structured", "All", "<code>catalogue/*.json</code>"],
        ["Resumes", "Semi-structured", "Onboarding", "profile <code>resume</code> (skills + free-text summary)"],
        ["Interview feedback (positives / gaps)", "Semi-structured", "Onboarding", "profile <code>interview_feedback</code>"],
        ["Week-1 “unsaid” expectation notes", "Unstructured", "Onboarding", "profile <code>week1_notes</code>"],
        ["Appraisals, 360° and mentor feedback", "Semi-structured", "Promotion", "profile <code>appraisals</code>, <code>feedback_360</code>"],
        ["PoC / assignment briefs", "Unstructured", "PoC shift", "profile <code>assignment.brief_text</code>"],
        ["Ad-hoc documents (KT docs, meeting notes, guides)", "Unstructured", "All", "<code>adhoc/*.md</code> with front-matter metadata"],
    ])
    lat = [x["latency_ms"] for x in d["diffs"].values()]
    metrics = table(["Type", "Metric", "Definition", "Measured"], [
        ["Business", "Plan relevance", "Share of plan modules traceable to a JD / unsaid gap (every item carries a <code>reason</code>)", "100% by construction"],
        ["Business", "Skill lift after training", "Σ (level demonstrated in a passed module evaluation − baseline level)", f"+{sum(x['lift_points'] for x in d['lift'].values())} level points over {len(d['lift'])} showcase employees (§7.4)"],
        ["ML/AI", "Rubric clarity", "Every module has task, weighted criteria, pass threshold and named reviewer", "100% (test-enforced)"],
        ["ML/AI", "Unsaid-requirement extraction", "Skills found in notes/docs that the JD misses, each with line-level provenance", "Case 1: 3 unsaid skills, all with provenance"],
        ["NFR", "Schedule-update latency", "Event received → new plan version + diff persisted", f"mean {mean(lat):.1f} ms, max {max(lat):.1f} ms"],
        ["NFR", "Fairness parity", "Counterfactual invariance to shift pattern / leave", f"{d['fair']['counterfactual_pass_rate']} over {d['fair']['employees_checked']} employees"],
        ["NFR", "Auditability", "Records with lineage (source sha256) + audit-log entries", "100%"],
    ])
    modes = table(["Run mode", "When", "Interfaces"], [
        ["Batch", "Pre-joining preparation, quarterly promotion sweeps", "<code>make run</code>, <code>POST /api/runs</code>, Prefect flow, <code>dvc repro</code>"],
        ["On-demand", "After a Week-1 check-in, a promotion nomination, PoC tagging", "<code>skillpath plan &lt;id&gt;</code>, <code>POST /api/employees/{id}/plan</code>"],
        ["Event-driven", "Leave / shift change, release crunch, travel, PoC deadline shift", "<code>POST /api/events</code> (webhook), file-drop listener"],
    ])
    return f"""
<section id="s2"><h2>2. Problem framing &amp; CONOPS</h2>
<p>Enterprise L&amp;D usually offers static, generic catalogues. SkillPath AI builds a learning path from each
person's actual gap, and covers three transitions:</p>
<ul>
  <li><b>New-hire onboarding:</b> resume, interview feedback, the JD, and the Week-1 “unsaid” expectations
  (undocumented handoffs, legacy tools, informal stakeholder expectations).</li>
  <li><b>Internal promotion:</b> the target-role JD and competency matrix, appraisals, project history and 360° feedback.</li>
  <li><b>Work-stack / PoC shift:</b> the current stack, the assignment brief, the target platform and a tight deadline.</li>
</ul>
<h3>2.1 Personas</h3>{personas}
<h3>2.2 Human–AI interaction posture and must-not-do boundaries</h3>
<p><b>AI recommends and drafts; humans review and approve.</b> Every plan version, including every automatic
reschedule, is created as <code>PENDING_APPROVAL</code>. Only the plan's designated approver role (reporting
manager or PoC manager) can approve or reject it, and the API and the service layer both enforce that. The
system must never:</p>
<ul><li>auto-approve a promotion, or present a plan as a promotion decision;</li>
<li>auto-fail probation: a failed evaluation produces a remediation proposal, not a verdict;</li>
<li>drop modules or change someone's allocation when a deadline is at risk (it presents options to the PoC manager);</li>
<li>use shift pattern, rotational duty or approved leave to score people (they only move dates; §6.3);</li>
<li>expose interview notes, committee inputs or calendar details outside the permitted roles;</li>
<li>use future outcomes (promotion results, post-training scores) as features (§6.2).</li></ul>
<h3>2.3 Operational constraints</h3>
<ul>
  <li>Personal data is processed under India's DPDP Act 2023 (§5.5).</li>
  <li>Learning time is scarce (1.5–10 h/week) and competes with delivery.</li>
  <li>Plans must respect module prerequisites.</li>
  <li>Inputs are messy: free-text notes, conflicting feedback, missing feeds and outdated JD versions.</li>
</ul>
<h3>2.4 Data source map</h3>{sources}
<h3>2.5 Run modes</h3>{modes}
<h3>2.6 Success metrics</h3>{metrics}
</section>"""


def s3_arch(d: dict) -> str:
    layers = table(["Layer (<code>backend/src/skillpath/…</code>)", "Responsibility"], [
        ["<code>core</code>", "Settings (every path from one root), structured + audit logging, I/O"],
        ["<code>domain</code>", "Vocabulary (enums), typed contracts (pydantic), raw-record schemas, catalogue logic (JD baseline, module selection, ordering), skill taxonomy"],
        ["<code>governance</code>", "PII masking &amp; pseudonymisation; RBAC (field visibility + API authorisation)"],
        ["<code>stores</code>", "Data-lake access, effective state (Silver + event log), OLTP, OLAP, vector store, plan repository"],
        ["<code>pipeline</code>", "<code>s1_ingestion · s2_quality_gates · s3_storage · s4_feature_store · s5_planning · s6_fairness_audit · s7_schedule_events · s8_evaluation_results</code>"],
        ["<code>orchestration</code>", "Stage registry, plain runner, Prefect flow, run manifests, drift monitoring"],
        ["<code>interfaces</code>", "Services (single entry point), CLI, FastAPI app with routers"],
    ])
    contracts = table(["#", "Stage", "Reads", "Writes (validated contract)"], [
        ["1", "Ingestion", "<code>data/synthetic/**</code>", "Bronze envelopes (source path, sha256, run id, payload)"],
        ["2", "Quality gates", "Bronze", "<code>SilverProfile</code>, <code>Schedule</code>, masked ad-hoc docs, reference data; quarantine records; PII-vault rows"],
        ["3", "Storage", "Silver", "OLAP tables; vector index"],
        ["4", "Feature store", "Effective Silver", "Offline (DuckDB) + online (SQLite) features from one function; feature snapshots"],
        ["5", "Planning", "Features, Silver, vector store", "<code>Plan</code> versions → OLTP + OLAP + JSON/Markdown"],
        ["6", "Fairness audit", "Effective Silver, features, plans", "Fairness report + DVC metrics"],
        ["7", "Schedule events", "<code>ScheduleEvent</code>, active plan", "<code>Plan</code> v(N+1), <code>Diff</code>, durable event-log entry"],
        ["8", "Evaluation results", "Rubric scores from a designated reviewer", "<code>EvaluationResult</code>; <code>SkillLift</code> metric"],
    ])
    return f"""
<section id="s3"><h2>3. Architecture</h2>
{fig("../diagrams/01_system_overview.svg", "System overview: sources → Bronze → quality gates → Silver/Quarantine → serving stores → features → planning, with the event-driven reschedule loop and human approval.")}
<h3>3.1 Repository organised by pipeline stage</h3>
{table(["Folder", "Contents"], [
    ["<code>backend/</code>", "Python package <code>skillpath</code> (pipeline, orchestrators, API) · <code>tests/unit</code>, <code>tests/integration</code>"],
    ["<code>frontend/</code>", "React + Vite + TypeScript UI; API types generated from the OpenAPI schema"],
    ["<code>config/</code>", "Versioned <code>rules.yaml</code>, <code>feature_registry.yaml</code>, <code>rbac.yaml</code>"],
    ["<code>data/synthetic/</code>", "Source inputs: 4 showcase cases + 20 generated employees, catalogue, JDs, schedules, events, ad-hoc docs"],
    ["<code>runtime/</code>", "All generated state (lake, stores, events, outputs, logs); git-ignored, rebuilt by the pipeline"],
    ["<code>docs/</code>, <code>report/</code>", "Design docs; this report, diagrams, screenshots, curated sample outputs"],
    ["<code>dvc.yaml</code>, <code>Makefile</code>", "DVC stage pipeline; one entry point for every command"],
])}
<h3>3.2 Backend layers</h3>
<p>Dependencies flow one way:
<code>core → domain → governance → stores → pipeline → orchestration → interfaces</code>. Inside
<code>pipeline</code>, stage <i>sN</i> may import only <i>s1…sN</i>. A unit test parses every import and fails the
build on any violation, so the layering cannot erode.</p>{layers}
<h3>3.3 Stage contracts</h3>
<p>Each stage writes through <code>stores/</code>, and its outputs are validated against typed contracts
(<code>domain/models.py</code>) that forbid unknown fields. The API uses the same contracts as its response models,
and the UI's TypeScript types are generated from them.</p>{contracts}
</section>"""


def s4_ingest(d: dict) -> str:
    m = d["manifest"]
    ing = stage(m, "ingestion")["result"]
    env = {k: v for k, v in d["bronze1"].items() if k != "payload"}
    env["payload"] = "{ … the source record … }"
    flows = table(["Category", "Sources", "Format", "Bronze path", "Records"], [
        ["Employee &amp; role profiles", "resumes, JDs, interview/appraisal/360 feedback, Week-1 notes, PoC briefs", "JSON", "<code>lake/bronze/profiles/</code>", ing["by_category"]["profiles"]],
        ["Learning &amp; rubric catalogue", "modules, prerequisites, evaluation templates, SME directory, skill taxonomy", "JSON", "<code>lake/bronze/catalogue/</code>", ing["by_category"]["catalogue"]],
        ["Roles", "versioned job descriptions", "JSON", "<code>lake/bronze/roles/</code>", ing["by_category"]["roles"]],
        ["Schedule &amp; workload signals", "HRMS leave / shift feeds, calendars (+ live events via the webhook)", "JSON", "<code>lake/bronze/schedules/</code>", ing["by_category"]["schedules"]],
        ["Ad-hoc documents", "KT documents, meeting notes, PoC guides", "Markdown + front matter", "<code>lake/bronze/adhoc/</code>", ing["by_category"]["adhoc"]],
    ])
    needle = '"run_id": "' + m["run_id"] + '"'
    run_lines = [ln for ln in d["audit"] if needle in ln] or d["audit"]
    audit = [ln for ln in run_lines if '"action": "ingest"' in ln][:3] + \
            [ln for ln in run_lines if '"action": "quarantine"' in ln][:1]
    layers = table(["Layer", "Technology", "Holds", "Purpose"], [
        ["Bronze", "JSON files", "Immutable enveloped source records + content hash", "Lineage, replay"],
        ["Silver", "JSON files (validated contracts)", "Masked, pseudonymised profiles, schedules, docs, reference data, feature snapshots", "Clean analytical input"],
        ["Quarantine", "JSON files", "Failed records (masked) + every issue + routing", "Human review queue"],
        ["OLAP warehouse", "DuckDB", "<code>dim_employee, fact_evidence, dim_module, dim_jd, feature_values_offline, quality_results, plan_history, schedule_events</code>", "History, analytics, offline features"],
        ["Vector / document store", "TF-IDF index (deterministic, DVC-tracked) + optional ChromaDB with all-MiniLM-L6-v2 embeddings", "Current JDs, rubrics, module descriptions, masked KT/PoC docs", "Retrieve reference docs for plans; semantic search"],
        ["OLTP operational store", "SQLite", "<code>plans, active_plan, timeline_items, approvals, online_features, events_processed, pii_vault</code>", "Low-latency active plans; durable event log; restricted vault"],
    ])
    s1 = d["silver1"]["unstructured"]
    rows = []
    for status, items in (("unsaid", s1["unsaid"]), ("confirmed", s1["confirmed"])):
        for it in items:
            for prov, ev in zip(it["provenance"], it["evidence"]):
                rows.append([badge(status, "warn" if status == "unsaid" else ""), e(it["skill"]), it["level"],
                             f"“{e(ev)}”", f"<code>{e(prov['source'])}:L{prov['line']}</code>"])
    return f"""
<section id="s4"><h2>4. Data ingestion &amp; multi-layer storage</h2>
<h3>4.1 Ingestion flows</h3>{flows}
<p>Every source file is copied into Bronze inside an <b>envelope</b> that records where it came from and its content
hash, so any downstream record can be traced back to the exact source bytes:</p>{code(json.dumps(env, indent=2, ensure_ascii=False))}
<ul>
  <li><b>Retries:</b> reads go through a retry wrapper with exponential back-off on transient errors.
  Fault injection (<code>SKILLPATH_FLAKY=0.3</code>) demonstrates it.</li>
  <li><b>Failure handling:</b> a permanent failure is logged and the batch continues.</li>
  <li><b>Audit trail:</b> every ingest, pass, quarantine and reschedule writes an append-only audit line:</li>
</ul>
{code(chr(10).join(audit))}
<h3>4.2 Multi-layer storage</h3>
{fig("../diagrams/02_storage_layers.svg", "Storage layers and what each holds.", "92%")}{layers}
<h3>4.3 Unstructured inputs: parsing, reconciliation and provenance</h3>
<p>Week-1 notes, PoC briefs and ad-hoc documents are processed in four steps:</p>
<ol>
  <li><b>PII masking:</b> regex PII first, then the data principal's own name.</li>
  <li><b>Parsing:</b> each line is matched against the skill taxonomy. Ownership language (“own”, “on-call”,
  “responsible”, “must”) raises the required level to 3; a plain mention sets level 2.</li>
  <li><b>Reconciliation:</b> each finding is checked against the formal JD, or the assignment's target stack.
  Skills already in the JD are <i>confirmed</i> (and may raise the level); skills absent from it are
  <i>unsaid</i> requirements added to the plan.</li>
  <li><b>Provenance:</b> every finding keeps its source, line number and extractor.</li>
</ol>
<p><b>Optional LLM extractor</b> (<code>SKILLPATH_EXTRACTOR=llm</code>). Claude also reads the <i>masked</i> text,
returning structured JSON with the skill id constrained to the taxonomy. Its findings are additive to the rules,
validated against the taxonomy and the source lines, and every requirement they support is flagged
<code>needs_human_review</code>. It is off by default, and in evidence runs, to keep the runs reproducible.</p>
<p>Real output for Case 1, merged from the Week-1 notes and the KT document:</p>
{table(["Status", "Skill", "Level", "Evidence (masked)", "Provenance"], rows, "small")}
</section>"""


def s5_quality(d: dict) -> str:
    q = d["quar"]
    qrows = []
    for rid in sorted(q):
        crit = [i for i in q[rid]["issues"] if i["severity"] == "CRITICAL"]
        qrows.append([f"<b>{rid}</b>", len(crit), "<br/>".join(e(i["detail"]) for i in crit), e(q[rid]["routed_to"])])
    checks = table(["Check", "Severity", "Fallback / routing"], [
        ["Schema: types, levels 0–5, valid dates, experience ≥ 0", sev("CRITICAL"), "Quarantine"],
        ["Mandatory fields per track (<code>rules.yaml</code>)", sev("CRITICAL"), "Quarantine"],
        ["JD version missing / unknown", sev("CRITICAL"), "Quarantine"],
        ["JD version superseded", sev("WARN"), "Re-pin to the current JD; manager confirmation"],
        ["Unknown skill ids", sev("WARN"), "Ignored for scoring; taxonomy review"],
        [f"Sharp feedback conflict (rating spread ≥ {d['rules']['quality_gates']['feedback_conflict_spread']} on one skill)", sev("CRITICAL"), "L&amp;D calibration queue"],
        ["Temporal contradictions (joining after as-of date, notes before joining, deadline ≤ start)", sev("CRITICAL"), "Quarantine"],
        ["Missing HRMS schedule feed", sev("WARN"), f"Conservative {d['rules']['quality_gates']['missing_schedule_fallback_hours']} h/week; manager confirmation"],
        ["PII in free text (email, phone, Aadhaar, PAN, own name)", sev("FIXED"), "Masked in place"],
        ["Catalogue integrity (missing prerequisite, cycle, rubric weights ≠ 1)", sev("CRITICAL"), "<b>Stage fails</b>, since every plan depends on the catalogue"],
    ])
    raw = d["raw4"]["resume"]["summary"]
    masked = q["REC-4004"]["record_masked"]["resume"]["summary"]
    roles = d["rbac"]["roles"]
    classes = ["identity_pii", "interview_notes", "appraisal_notes", "committee_inputs"]
    rbac_rows = [[f"<code>{r}</code>"] + ["✓" if c in v["can_view"] else "–" for c in classes] + [e(v["calendar"].replace("_", " "))]
                 for r, v in roles.items()]
    api_rows = [[f"<code>{p}</code>", ", ".join(rs)] for p, rs in d["rbac"]["api_access"].items()]
    dpdp = table(["DPDP principle", "Control in SkillPath AI"], [
        ["Lawful basis", "Legitimate use for employment purposes; notice to employees describing L&amp;D processing"],
        ["Purpose limitation", "Data used only for L&amp;D plans; per-role RBAC; committee inputs never feed features"],
        ["Data minimisation", "Silver keeps no direct identifiers; calendars shared as busy/free"],
        ["Accuracy", "Quality gates; correction path through the L&amp;D review queue"],
        ["Storage limitation", "Retention per layer; quarantine purged after review; <code>runtime/</code> is rebuildable"],
        ["Security safeguards", "Restricted PII vault, salted pseudonyms, masked quarantine, append-only audit log"],
        ["Data-principal rights", "DPO role can access / correct / erase vault rows; erasure cascades by <code>employee_key</code>"],
        ["Breach readiness", "Audit log and run manifests identify affected records and runs"],
    ])
    gate = stage(d["manifest"], "quality_gates")["result"]
    return f"""
<section id="s5"><h2>5. Data quality, privacy &amp; governance</h2>
<h3>5.1 Quality gates</h3>
<p>Every Bronze record is validated before it can reach the feature pipeline. The outcome depends on severity:</p>
<ul>
  <li><b>CRITICAL:</b> the record is quarantined and routed for human review.</li>
  <li><b>WARN:</b> the record passes with a documented fallback.</li>
  <li><b>FIXED:</b> the problem was auto-remediated.</li>
</ul>
{fig("../diagrams/04_quality_gate_routing.svg", "Quality-gate routing: pass to Silver, quarantine, or pass with fallback.", "62%")}
{checks}
<h3>5.2 Pass vs quarantine on the synthetic data</h3>
<p>{d['n_profiles']} profile records → <b>{len(gate['passed'])} passed</b>, <b>{len(gate['quarantined'])} quarantined</b>.
Each quarantined record fails for a different reason. Case 4 was deliberately malformed:</p>
{table(["Record", "Critical", "Reasons", "Routed to"], qrows, "small")}
{shot("02_quality_gates", "Quality-gates page: REC-4004 quarantined with every issue, its severity and fallback, plus its source hash.")}
<h3>5.3 PII masking and pseudonymisation</h3>
{table(["", "Resume summary of REC-4004"], [["Raw (Bronze)", f"<code>{e(raw)}</code>"], ["Stored (Quarantine)", f"<code>{e(masked)}</code>"]], "small")}
<p>Pseudonymisation works as follows:</p>
<ul>
  <li><code>employee_key = EK-</code> + sha256(salt : employee_id)[:10].</li>
  <li>Direct identifiers go <b>only</b> to the OLTP <code>pii_vault</code>.</li>
  <li>Other people named in free text (colleagues, previous owners, stakeholders) are masked as
  <code>[PERSON_MASKED]</code>, using the HR staff directory plus every employee in the batch.</li>
  <li>An integration test asserts that no name, email, phone number or employee id appears anywhere in Silver.</li>
  <li>Quarantine records are masked too, so raw PII is never stored outside the vault.</li>
</ul>
<h3>5.4 Role-based access control</h3>
<p>Field-level visibility per role (<code>config/rbac.yaml</code>):</p>
{table(["Role", "Identity PII", "Interview notes", "Appraisal / 360", "Committee inputs", "Calendar"], rbac_rows, "small")}
<p>API authorisation per action. The caller's role arrives in the <code>X-Role</code> header (plus
<code>X-User</code> for self-scoped roles); this is demo-grade, not authentication. A missing or unknown role gets
401, and a denied action gets 403. Employees can only access their own records:</p>
{table(["Permission", "Roles"], api_rows, "small")}
{shot("07_role_based_view", "Role-based view: the same promotion candidate as the reporting manager (committee notes redacted) and the promotion committee see it.")}
<h3>5.5 DPDP Act 2023 alignment</h3>{dpdp}
</section>"""


def s6_features(d: dict) -> str:
    reg = d["registry"]
    frows = [[f"<code>{f['name']}</code>", e(f["group"]), e(", ".join(f["tracks"])), e(f["formula"]),
              e("; ".join(f.get("safeguards", [])) or "–")] for f in reg["features"]]
    g2 = d["feat2"]["guard_report"]
    fair = d["fair"]
    par = []
    for dim, groups in fair["group_parity"].items():
        for grp, v in groups.items():
            par.append([e(dim), e(grp), v["n"], v["mean_jd_match"], v["mean_gap_points"], v["mean_modules"]])
    skew = stage(d["manifest"], "feature_store")["result"]["skew_mismatches"]
    return f"""
<section id="s6"><h2>6. Feature engineering &amp; feature store</h2>
<h3>6.1 Features and metadata</h3>
<p>One function, <code>compute_features()</code>, is the only feature implementation, and all three tracks share
the same transformation logic:</p>
<ul>
  <li>the <b>offline</b> batch path writes DuckDB <code>feature_values_offline</code> (point-in-time, versioned);</li>
  <li>the <b>online</b> on-demand path writes SQLite <code>online_features</code>.</li>
</ul>
<p>The registry (<code>config/feature_registry.yaml</code>, version <code>{e(reg['registry_version'])}</code>) is the
metadata source shown below:</p>
{table(["Feature", "Group", "Tracks", "Formula", "Safeguards"], frows, "small")}
<h3>6.2 Leakage prevention</h3>
<ul>
  <li><code>point_in_time()</code> drops evidence and appraisals dated after the as-of date, and removes outcome
  labels and committee inputs.</li>
  <li><code>assert_no_forbidden()</code> raises if <code>{e(', '.join(reg['forbidden_inputs']))}</code> reaches the
  feature inputs, even nested or as a <code>type</code> value.</li>
</ul>
<p>Case 2 deliberately carries <i>future</i> labels (a 2027 promotion outcome and a post-training score). The guard
report for that employee:</p>
{code(json.dumps(g2, indent=2))}
<h3>6.3 Training-serving skew and fairness</h3>
<p><b>Skew:</b> offline and online values come from the same call, and a skew check compares the two stores on
every run. Mismatches in the evidence run: <b>{sum(len(v) for v in skew.values())}</b>.</p>
<p><b>Fairness:</b> fitment features never read the schedule. Shift pattern and leave can move <i>dates</i>, but never
scores or module selection. The fairness-audit stage proves this for every employee: it flips the shift pattern,
adds a seven-week leave, and requires identical scores and selected modules.</p>
<p>Counterfactual pass rate: <b>{fair['counterfactual_pass_rate']}</b> over {fair['employees_checked']} employees.
Group parity is reported for review; differences come from different skill profiles, since the counterfactual
proves invariance:</p>
{table(["Dimension", "Group", "n", "Mean JD match", "Mean gap points", "Mean modules"], par, "small")}
<p><b>Parity alerts:</b> a group with n ≥ {d['rules']['fairness']['min_group_size']} whose mean plan size falls outside
{d['rules']['fairness']['parity_ratio_band'][0]}–{d['rules']['fairness']['parity_ratio_band'][1]}× the population
mean raises a <code>fairness_parity</code> drift trigger for L&amp;D review. Alerts in the evidence run:
<b>{len(fair.get('parity_alerts', []))}</b>.</p>
{shot("08_feature_store_E2002", "Feature-store page for the promotion candidate: zero skew mismatches, leakage guard blocking future outcome labels, feature values next to the registry formulas.", crop=1250)}
</section>"""


def plan_table(p: dict) -> str:
    rows = []
    for i in p["items"]:
        ev = i["evaluation"]
        rev = "<br/>".join(f"{e(r['role'].replace('_', ' '))} <code>{e(r['id'])}</code>" for r in ev["reviewers"])
        rows.append([i["seq"], f"<b>{e(i['module_id'])}</b> {e(i['title'])}", badge(i["priority"], "info" if i["priority"] == "core" else ""),
                     i["hours"], f"{i['start_date'][5:]} → {i['end_date'][5:]}", ev["checkpoint_date"][5:],
                     f"{e(ev['evaluation_type'].replace('_', ' '))} ({e(ev['rubric_id'])} v{e(ev['rubric_version'])})",
                     ev["pass_threshold"], rev])
    return table(["#", "Module", "Priority", "h", "Dates", "Check", "Evaluation", "Pass ≥", "Reviewers"], rows, "small")


def diff_table(df: dict) -> str:
    rows = [[f"{e(r['module_id'])} {e(r['title'])}", f"{r['end'][0][5:]} → {r['end'][1][5:]}",
             f"{r['checkpoint'][0][5:]} → {r['checkpoint'][1][5:]}",
             badge(f"{r['shift_days']:+d} d", "warn" if r["shift_days"] > 0 else "")] for r in df["modules"]]
    return table(["Module", "End v1 → v2", "Checkpoint v1 → v2", "Shift"], rows, "small")


def s7_planning(d: dict) -> str:
    summ = []
    for rid in SHOWCASE:
        p1, p2 = d["plans"][(rid, 1)], d["plans"][(rid, 2)]
        df = d["diffs"][d["key"][rid]]
        ev = df["event"]
        evtxt = (f"{e(ev['type'])} {ev.get('start') or ''}–{ev.get('end') or ''}, {ev['hours_per_week']} h/wk"
                 if ev.get("hours_per_week") is not None else f"{e(ev['type'])} → {ev['new_deadline']}")
        summ.append([e(CASE_LABEL[rid]), f"{p1['summary']['modules']} modules · {p1['summary']['total_hours']} h",
                     f"{round(p1['gap_summary']['jd_match_score'] * 100)}%",
                     e(", ".join(p1["gap_summary"]["unsaid_skills"]) or "–"), p1["summary"]["final_checkpoint"],
                     evtxt, f"{p2['summary']['final_checkpoint']} ({df['plan_slip_days']:+d} d) {badge(p2['timeline_status']['status'], 'bad' if p2['timeline_status']['status'] == 'AT_RISK' else 'ok')}"])
    rb = d["rubrics"]["RB-HANDSON"]
    p3 = d["plans"][("REC-3003", 2)]
    opts = p3["timeline_status"].get("options_for_human") or {}
    k1, k2 = d["key"]["REC-1001"], d["key"]["REC-2002"]
    return f"""
<section id="s7"><h2>7. Plan, evaluation &amp; schedule engine</h2>
<h3>7.1 Plan generation</h3>
<ol>
  <li><b>Requirements.</b> The formal baseline (the pinned JD version, or the PoC target stack), plus the unsaid
  requirements, plus any levels raised by the notes. Current levels are the self-declared or assessed base,
  overridden by point-in-time evidence.</li>
  <li><b>Module selection</b> (pure catalogue logic):
    <ul>
      <li>pick the smallest level-step module first for each gap;</li>
      <li>add unmet prerequisites, and skip prerequisites the learner already satisfies;</li>
      <li>flag to L&amp;D any skill that no catalogue module can reach.</li>
    </ul></li>
  <li><b>Ordering.</b> A topological sort (Kahn), with ties broken by gap severity. A prerequisite of a core module
  is itself core.</li>
  <li><b>Scheduling.</b>
    <ul>
      <li>Capacity is counted per working day, in minutes (weekly hours ÷ 5).</li>
      <li>Leave, crunch, travel and shift windows override that capacity.</li>
      <li>Modules run sequentially, so each one starts strictly after its prerequisites end (re-validated on every reschedule).</li>
      <li>Each evaluation checkpoint is the module's end + {d['rules']['plan']['review_buffer_working_days']} working days.</li>
    </ul></li>
  <li><b>Evaluation per module:</b>
    <ul>
      <li>a hands-on task or PoC demo;</li>
      <li>a versioned rubric with weighted criteria and a pass threshold;</li>
      <li><b>named reviewers</b>: SME; manager + mentor; or PoC manager + SME;</li>
      <li>mandatory sign-off, and a non-punitive <code>on_fail</code>.</li>
    </ul></li>
  <li><b>Deadline risk.</b> A PoC plan whose final checkpoint passes the deadline is marked <b>AT_RISK</b>. The
  system lists options (the h/week needed, and the supplementary modules that could be deferred); the PoC
  manager decides.</li>
</ol>
<p>Example rubric <b>{e(rb['rubric_id'])} v{e(rb['version'])}</b> ({e(rb['evaluation_type'].replace('_', ' '))}, pass ≥
{rb['pass_threshold']}): {e(' · '.join(f"{c['name']} {round(c['weight'] * 100)}%" for c in rb['criteria']))}.</p>
<h3>7.2 Outputs for the three employee cases, before and after a schedule disruption</h3>
{table(["Case", "Plan v1", "JD match", "Unsaid skills", "v1 ends", "Disruption event", "v2 ends"], summ, "small")}
<h4>Case 1: plan v1 (prerequisite-ordered, with evaluation criteria)</h4>{plan_table(d['plans'][('REC-1001', 1)])}
{shot("03_plan_onboarding_E1001", "Plan page, Case 1: Gantt timeline (approved leave shaded), skill-gap bars, unsaid requirements with provenance.", crop=1500)}
<h3>7.3 Event-driven schedule recalculation</h3>
{fig("../diagrams/03_event_reschedule.svg", "Event-driven reschedule: validate → idempotency → effective state → re-simulate with the same module order → validate prerequisites → new version + diff → human decision.")}
<p>A schedule-change event is validated against the <code>ScheduleEvent</code> contract. The plan is then
re-simulated from its start with the <b>same module order</b>, so content never changes because of capacity.
Prerequisites are re-checked, and the result is stored as v(N+1) with a versioned timeline diff.</p>
<p>Events are kept in a durable OLTP event log, which every stage reads as part of the <i>effective state</i>.
Re-runs and on-demand regeneration therefore keep event effects. Regeneration with unchanged content creates
no new version, so approvals are preserved.</p>
<h4>Case 1: two-week release crunch, 6 → 1.5 h/week</h4>{diff_table(d['diffs'][k1])}
{shot("04_schedule_change_E1001", "Schedule-change page, Case 1: before (dashed) vs after (solid) Gantt with the crunch and leave windows, and the timeline diff.", crop=1350)}
<h4>Case 2: client travel, 1 h/week</h4>{diff_table(d['diffs'][k2])}
<h4>Case 3: PoC deadline pulled in from {d['plans'][('REC-3003', 1)]['deadline']} to {p3['deadline']}</h4>
<p>Dates are unchanged, but the final checkpoint ({p3['summary']['final_checkpoint']}) now falls after the
deadline, so the plan is <b>AT_RISK</b>. The options presented to the PoC manager are:</p>
<ul>
  <li>raise learning time to <b>{opts.get('weekly_hours_needed_to_meet_deadline')} h/week</b>, or</li>
  <li>defer the supplementary modules {e(', '.join(opts.get('deferrable_supplementary_modules', [])) or 'none')}.</li>
</ul>
<p>{e(opts.get('note', ''))}</p>
{shot("05_schedule_change_poc_E3003", "Schedule-change page, Case 3: deadline pulled in, plan AT_RISK, deadline marker on the Gantt.", crop=1000)}
{s7_eval(d)}
</section>"""


def s7_eval(d: dict) -> str:
    rows, lift_rows = [], []
    for rid in SHOWCASE:
        lift = d["lift"].get(d["key"][rid])
        if not lift:
            continue
        for r in lift["results"]:
            rows.append([e(CASE_LABEL[rid].split(" · ")[0]), f"<b>{e(r['module_id'])}</b>", f"{e(r['reviewer_role'].replace('_', ' '))} <code>{e(r['reviewer_id'])}</code>",
                         r["weighted_score"], r["pass_threshold"], badge("passed" if r["passed"] else "not yet", "ok" if r["passed"] else "warn"),
                         e(r["next_step"])])
        lift_rows.append([e(CASE_LABEL[rid]), f"{lift['modules_evaluated']}/{lift['modules_total']}", lift["modules_passed"],
                          e(", ".join(f"{s} {v['baseline']}→{v['after']}" for s, v in lift["per_skill"].items()) or "–"),
                          f"<b>+{lift['lift_points']}</b>"])
    return f"""<h3>7.4 Post-training evaluation results and skill lift</h3>
<p>Stage 8 closes the loop. A <b>designated reviewer</b> of the module records a 0–100 score per rubric criterion;
any other role gets 403. The weighted score is compared with the rubric's pass threshold:</p>
<ul>
  <li><b>pass:</b> the module's skill levels are recorded as demonstrated, and the module is signed off;</li>
  <li><b>fail:</b> the result is a remediation proposal, never a verdict on the person.</li>
</ul>
<p><b>Skill lift</b> = Σ (demonstrated level − baseline level), where the baseline is the point-in-time feature
snapshot. Sample results recorded in the evidence run:</p>
{table(["Case", "Module", "Reviewer", "Score", "Pass ≥", "Outcome", "Next step"], rows, "small")}
{table(["Case", "Evaluated", "Passed", "Skills demonstrated", "Skill lift"], lift_rows, "small")}"""


def s8_ops(d: dict) -> str:
    m = d["manifest"]
    st = [[e(s["stage"]), badge(s["status"], "ok"), f"{s['duration_ms']} ms"] for s in m["stages"]]
    logs = []
    for ln in d["log_lines"]:
        j = json.loads(ln)
        extra = " ".join(f"{k}={v}" for k, v in j.items() if k not in ("ts", "run_id", "stage", "level", "msg")
                         and not isinstance(v, (dict, list)))
        logs.append(f"{j['ts'][11:23]} {j['level']:<5} {j['stage']:<15} {j['msg']} {extra}".rstrip())
    keep = [ln for ln in logs if "stage " in ln or "QUARANTINE" in ln or "rescheduled" in ln or "run " in ln][:26]
    pf = d["prefect"]
    pref = table(["Task", "State", "Run time (s)"], [[e(t["task"]), badge(t["state"], "ok"), t["run_time_s"]] for t in pf["task_runs"]], "small") if pf else ""
    lock = d["dvc_lock"]["stages"]
    dvc_rows = [[f"<code>{n}</code>", len(s.get("deps", [])), ", ".join(f"<code>{o['path'].removeprefix('runtime/')}</code>" for o in s.get("outs", []))]
                for n, s in lock.items()]
    snap = m.get("drift", {}).get("snapshot", {})
    th = d["rules"]["drift"]
    drift = table(["Trigger", "Signal (evidence run)", "Threshold", "Continual-learning action"], [
        ["JD evolution", e(json.dumps(snap.get("current_jd_versions"))), "any version change vs previous run", "Re-run gap features for the role; L&amp;D reviews affected plans"],
        ["Feature distribution shift", f"mean JD match {snap.get('mean_jd_match')}", f"|Δ| &gt; {th['mean_jd_match_shift']}", "Inspect upstream data; recalibrate scoring rules"],
        ["New tech stacks / PoCs", f"unknown-term ratio {snap.get('unknown_term_ratio')}", f"&gt; {th['unknown_term_ratio']}", "Extend the skill taxonomy and catalogue"],
        ["Chronic team overload (per reporting manager)", f"{sum(1 for t in (snap.get('team_slippage') or {}).values() if t['events'])} teams with events; max {max([t['events_per_plan'] or 0 for t in (snap.get('team_slippage') or {}).values()] or [0])} events/plan",
         f"&gt; {th['team_events_per_plan']} events/plan or &gt; {th['team_avg_slip_days']} d avg slip", "Flag to L&amp;D: re-baseline team capacity, review delivery load"],
        ["Fairness parity", f"{len(snap.get('fairness_parity_alerts') or [])} alerts", f"group / population outside {d['rules']['fairness']['parity_ratio_band']}", "L&amp;D partner reviews group differences"],
        ["Recurring schedule slippage", f"{snap.get('avg_plan_slip_days')} slip days avg · {snap.get('events_per_plan')} events/plan",
         f"&gt; {th['avg_plan_slip_days']} d or &gt; {th['events_per_plan']}/plan", "Lower default capacity; flag overloaded teams to L&amp;D"],
    ])
    versioned = table(["Artefact", "How it is versioned"], [
        ["Code, config, source data", "git (phase-labelled commits); config files carry their own versions"],
        ["Decision rules", f"<code>rules_version</code> = {e(d['rules']['rules_version'])} (recorded in every plan)"],
        ["Feature definitions", f"<code>registry_version</code> = {e(d['registry']['registry_version'])}"],
        ["Access policy", f"<code>rbac_version</code> = {e(d['rbac']['rbac_version'])}"],
        ["Catalogue, rubrics, taxonomy", f"catalogue {e(d['modules']['catalogue_version'])}; rubric versions per template; taxonomy {e(d['skills']['taxonomy_version'])}"],
        ["Datasets &amp; stage outputs", "sha256 of every input in the run manifest; <code>dvc.lock</code> pins every stage dependency and output"],
        ["Generated plans", "Every version kept in OLTP with its parent; JSON/Markdown export per version; diff per transition"],
    ])
    return f"""
<section id="s8"><h2>8. Versioning, orchestration &amp; monitoring</h2>
<h3>8.1 One stage registry, three orchestrators</h3>
{table(["Orchestrator", "Command", "Adds"], [
    ["Plain runner", "<code>make run</code>", "Zero-dependency default: fail-fast, stage timings, structured logs, run manifest"],
    ["Prefect", "<code>make flow</code>", "Task-level retries (ingestion), per-task state, run UI, path to scheduling"],
    ["DVC", "<code>make dvc</code>", "Incremental re-runs: only stages whose data, code or config changed; hash-pinned lineage"],
])}
<p>Record-level problems never fail a stage, because they are quarantined. A failing stage stops the stages
downstream of it, and the manifest records which stage failed and why.</p>
<h3>8.2 End-to-end execution evidence</h3>
<p>Run <code>{e(m['run_id'])}</code> (orchestrator: {e(m['orchestrator'])}, git <code>{e(m.get('git_commit'))}</code>,
{len(m['inputs_sha256'])} input and config files hashed):</p>
{table(["Stage", "Status", "Duration"], st, "small")}
<p>Structured stage-level log of the same run (excerpt from <code>pipeline.jsonl</code>):</p>{code(chr(10).join(keep))}
<h3>8.3 Prefect flow run</h3>{pref}
{fig("img/10_prefect.jpg", "Prefect UI: the skillpath-pipeline flow run completed, one task run per stage; task-level logs (cropped around Prefect's sign-up pop-up).")}
<h3>8.4 DVC pipeline</h3>
<p><code>dvc.yaml</code> declares each stage's dependencies (data, code, config) and outputs, and <code>dvc.lock</code>
pins their hashes. Editing <code>config/rules.yaml</code>, for example, marks exactly the quality-gate and planning
stages as stale. The fairness metrics are tracked with <code>dvc metrics show</code>.</p>
{table(["Stage", "Dependencies", "Outputs"], dvc_rows, "small")}
<h3>8.5 What is versioned</h3>{versioned}
<h3>8.6 Drift monitoring and continual-learning triggers</h3>
<p>Each run snapshots its drift signals and compares them with the previous run. Thresholds are in
<code>config/rules.yaml</code>:</p>{drift}
</section>"""


def s9_tools() -> str:
    return f"""
<section id="s9"><h2>9. Tool choices &amp; trade-offs</h2>
{table(["Need", "Choice", "Why", "Upgrade path"], [
    ["Language &amp; env", "Python 3.11 + uv; Node + npm", "One language per side; reproducible lockfiles", "—"],
    ["Contracts", "Pydantic v2, extra fields forbidden; TS types generated from OpenAPI", "One definition of every record shape, from producer through API to UI", "—"],
    ["Raw validation", "Pydantic schemas + rule checks", "Precise, explainable quarantine reasons", "Great Expectations"],
    ["Bronze / Silver", "JSON per record behind a lake-access module", "Inspectable in the demo; layout changes in one place", "Parquet + Delta/Iceberg"],
    ["OLAP", "DuckDB", "Embedded columnar SQL, zero ops", "Snowflake / BigQuery"],
    ["OLTP", "SQLite", "Transactional, zero ops, fast point lookups", "Postgres"],
    ["Vector store", "TF-IDF (deterministic, DVC) + optional ChromaDB with all-MiniLM-L6-v2 embeddings", "Reproducible by default; dense retrieval finds paraphrases with no keyword overlap", "Managed vector DB (pgvector)"],
    ["PII", "Regex (email, phone, Aadhaar, PAN) + own-name + directory-based person masking", "Deterministic, explainable, unit-tested", "Presidio (NER)"],
    ["Feature store", "Registry YAML + one shared compute function; offline DuckDB / online SQLite", "Skew-free pattern without Feast infrastructure", "Feast"],
    ["Orchestration", "Plain runner + Prefect + DVC over one stage registry", "Zero-dependency default; retries/UI; incremental, hash-pinned re-runs", "Prefect deployments / Airflow"],
    ["Events", "Webhook + file-drop listener, idempotent by event id; durable OLTP event log", "Easy to demo live; replay-safe", "Kafka / EventBridge"],
    ["API &amp; UI", "FastAPI (typed, routers) + React/Vite/TS", "Exposes all three run modes; clear live demo", "SSO/OIDC authentication"],
    ["Unstructured parsing", "Taxonomy extractor (always) + optional Claude extractor (structured output, additive, needs_human_review)", "Deterministic core; LLM catches paraphrased needs behind a review flag", "Evaluate LLM extraction precision on real labelled notes"],
    ["CI", "GitHub Actions: tests + DVC dry-run, UI type-check/build, API-contract drift check", "Every push proves the pipeline, UI and contract still agree", "—"],
])}
</section>"""


def s10_tests(d: dict) -> str:
    t = d["tests"]
    return f"""
<section id="s10"><h2>10. Testing &amp; verification</h2>
{table(["Suite", "Tests", "Covers"], [
    ["Unit", t["unit"], "PII masking order, pseudonym salting, catalogue selection/ordering/cycles, scheduler capacity and checkpoints, quality checks, leakage guards, contract validation, text extraction + provenance, diffs, RBAC, architecture rule"],
    ["Integration", t["integration"], "Full pipeline on an isolated copy of the data: quarantine, no PII in Silver (incl. other people named), re-pin/fallback, skew, leakage, fairness at population scale, prerequisite order, evaluation completeness, reschedules, AT_RISK, idempotency, byte-identical re-runs, B1/B2 regressions; real uvicorn API server: meta, typed plans, 401/403/404/409/422, self-scope, approvals, evaluation results + skill lift"],
])}
<p><b>Fresh-clone check:</b> on a clean clone from GitHub, <code>make setup → make run → make test → make build-ui →
make dvc → make flow</code> all succeed. <b>CI</b> (GitHub Actions) repeats the tests, the DVC dry-run, the UI build and
an API-contract drift check on every push. Two fresh runs produce byte-identical DVC outputs (test-enforced).</p>
</section>"""


def s11_limits() -> str:
    return """
<section id="s11"><h2>11. Limitations &amp; future work</h2>
<ul>
<li><b>Authentication.</b> The API's role header demonstrates the access policy, but it is not authentication. Production would take the role from an SSO/OIDC token.</li>
<li><b>Synthetic data.</b> All results come from 24 synthetic records. The fairness and drift thresholds are illustrative and should be recalibrated on a real population.</li>
<li><b>Person masking is directory-based.</b> Anyone missing from the HR directory or the batch is not caught. Next step: NER (Presidio) as a second layer.</li>
<li><b>LLM extraction</b> is optional and was verified with a fake client. Its precision on real notes still has to be measured, and it needs a DPDP review before masked notes go to an external processor. Runs with it enabled are not byte-reproducible.</li>
<li><b>Skill lift</b> counts demonstrated module levels. Longer-term on-the-job outcomes (performance, time to productivity) would need follow-up data.</li>
<li><b>Single-node stores</b> (SQLite, DuckDB, local files) suit the prototype. The upgrade paths are listed in §9.</li>
</ul>
</section>"""


def appendix() -> str:
    return f"""
<section id="s12"><h2>Appendix — running the prototype</h2>
{code('''make setup        # backend (uv, Python 3.11) + frontend (npm) dependencies
make run          # full pipeline + replay the sample schedule-change events
make test         # unit + integration tests
make dev          # API on :8000 + UI on :5173   (or: make build-ui && make api -> :8000)
make flow         # same pipeline as a Prefect flow
make dvc          # DVC pipeline;  make metrics  -> fairness metrics
make demo         # guided walkthrough;  report/demo_script.md -> 5-minute video script''')}
<p>Source code, documentation (<code>docs/</code>) and this report's generator (<code>report/build_report.py</code>)
are in the repository: <a href="{REPO_URL}">{REPO_URL}</a>.</p>
</section>"""


CSS = """
@page { size: A4; margin: 16mm 14mm 16mm 14mm;
        @bottom-right { content: "SkillPath AI · page " counter(page); font: 9px Inter, Helvetica, Arial, sans-serif; color: #667085; } }
* { box-sizing: border-box; }
body { font-family: Inter, "Segoe UI", Helvetica, Arial, sans-serif; color: #101828; font-size: 10.5pt; line-height: 1.5; margin: 0; }
h1 { font-size: 34pt; margin: 0 0 6px; color: #3730a3; letter-spacing: -0.5px; }
h2 { font-size: 16pt; color: #ffffff; background: #312e81; padding: 7px 12px; border-radius: 5px; margin: 0 0 12px; }
h3 { font-size: 12pt; color: #312e81; margin: 18px 0 6px; border-bottom: 1.5px solid #e0e7ff; padding-bottom: 3px; break-after: avoid; }
h4 { font-size: 10.5pt; margin: 12px 0 4px; break-after: avoid; }
section { margin-bottom: 8mm; }
section.title { padding-top: 70mm; break-after: page; }
section.toc { break-after: page; }
section#s1 { break-before: page; }
h2 { break-after: avoid; }
.kicker { text-transform: uppercase; letter-spacing: .12em; color: #6366f1; font-weight: 700; font-size: 10pt; margin-bottom: 10px; }
.subtitle { font-size: 15pt; color: #344054; max-width: 150mm; margin-bottom: 8px; }
.subtitle2 { font-size: 12pt; color: #667085; margin-bottom: 28px; }
table { border-collapse: collapse; width: 100%; margin: 8px 0 12px; font-size: 9.2pt; break-inside: auto; }
th { background: #eef2ff; color: #312e81; text-align: left; padding: 5px 7px; border: 1px solid #c7d2fe; }
td { padding: 4.5px 7px; border: 1px solid #e4e7ec; vertical-align: top; }
tr { break-inside: avoid; }
table.small { font-size: 8.4pt; }
table.meta td { border: none; padding: 3px 10px 3px 0; font-size: 10pt; }
table.meta td:first-child { color: #667085; width: 32mm; }
code { font-family: "JetBrains Mono", Menlo, Consolas, monospace; font-size: 0.86em; background: #f2f4f7; padding: 0 3px; border-radius: 3px; }
pre { font-family: Menlo, Consolas, monospace; font-size: 7.6pt; background: #f8fafc; border: 1px solid #e4e7ec; border-left: 3px solid #6366f1;
      padding: 8px 10px; white-space: pre-wrap; word-break: break-all; break-inside: avoid; margin: 6px 0 10px; }
figure { margin: 10px 0 14px; text-align: center; break-inside: avoid; }
figure img { max-width: 100%; border: 1px solid #e4e7ec; border-radius: 4px; }
figcaption { font-size: 8.6pt; color: #475467; margin-top: 4px; font-style: italic; }
.badge { display: inline-block; padding: 0 6px; border-radius: 9px; font-size: 7.8pt; font-weight: 700; background: #f2f4f7; color: #475467; white-space: nowrap; }
.badge.bad { background: #fef3f2; color: #b42318; } .badge.warn { background: #fffaeb; color: #b54708; }
.badge.info { background: #eef2ff; color: #3730a3; } .badge.ok { background: #ecfdf3; color: #067647; }
.toc ol { font-size: 11.5pt; line-height: 2; padding-left: 34px; } .toc a { color: #312e81; text-decoration: none; }
.note { font-size: 9pt; color: #667085; margin-top: 30px; border-top: 1px solid #e4e7ec; padding-top: 10px; }
a { color: #4338ca; }
ul, ol { margin: 4px 0 8px; padding-left: 20px; } li { margin: 2px 0; }
"""


def main() -> int:
    BUILD.mkdir(parents=True, exist_ok=True)
    d = load()
    # Prefect capture: compress into build/img
    pf = REPORT / "screenshots" / "10_prefect_flow_run.png"
    if pf.exists():
        im = Image.open(pf).convert("RGB")
        im.thumbnail((1400, 10_000))
        (BUILD / "img").mkdir(exist_ok=True)
        im.save(BUILD / "img" / "10_prefect.jpg", "JPEG", quality=80, optimize=True)
    body = "".join([title_page(d), toc(), s1_summary(d), s2_conops(d), s3_arch(d), s4_ingest(d), s5_quality(d),
                    s6_features(d), s7_planning(d), s8_ops(d), s9_tools(), s10_tests(d), s11_limits(), appendix()])
    html_doc = f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>SkillPath AI — Architecture &amp; Pipeline Report</title><style>{CSS}</style></head><body>{body}</body></html>'
    src = BUILD / "report.html"
    src.write_text(html_doc, encoding="utf-8")
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", "--virtual-time-budget=10000",
                    f"--print-to-pdf={OUT_PDF}", src.as_uri()], capture_output=True, check=True)
    print(f"✓ {OUT_PDF.relative_to(ROOT)}  ({OUT_PDF.stat().st_size / 1e6:.2f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
