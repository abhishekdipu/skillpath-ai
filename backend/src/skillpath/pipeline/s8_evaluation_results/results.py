"""Stage 8 - Evaluation results: the post-training feedback loop.

A designated reviewer records rubric scores for a module. The weighted score is compared with the rubric's pass
threshold. A pass records the skill levels the module teaches as DEMONSTRATED; a fail produces a remediation
proposal - never an automated verdict on the person (CONOPS must-not-do). Skill lift = demonstrated level -
baseline level (point-in-time features at plan time), summed over skills.
"""

from __future__ import annotations

from skillpath.core import log
from skillpath.domain.models import EvaluationResult, SkillLift, contract
from skillpath.governance.rbac import AccessDenied
from skillpath.stores import lake, oltp, plans

STAGE = "evaluation_results"


class EvaluationError(ValueError):
    pass


def score(rubric: dict, scores: dict[str, float]) -> tuple[float, bool]:
    """Weighted rubric score (0-100) and pass/fail against the rubric threshold."""
    names = {c["name"] for c in rubric["criteria"]}
    if set(scores) != names:
        raise EvaluationError(f"scores must cover exactly the rubric criteria {sorted(names)}")
    if any(not 0 <= v <= 100 for v in scores.values()):
        raise EvaluationError("every criterion score must be between 0 and 100")
    weighted = round(sum(scores[c["name"]] * c["weight"] for c in rubric["criteria"]), 2)
    return weighted, weighted >= rubric["pass_threshold"]


def record(employee_key: str, module_id: str, reviewer_role: str, reviewer_id: str, scores: dict[str, float],
           comment: str = "", version: int | None = None) -> dict:
    plan = (next((p for p in plans.versions(employee_key) if p["version"] == version), None)
            if version else plans.active(employee_key))
    if plan is None:
        raise EvaluationError(f"no plan version {version or 'active'} for {employee_key}")
    item = next((i for i in plan["items"] if i["module_id"] == module_id), None)
    if item is None:
        raise EvaluationError(f"{module_id} is not in {plan['plan_id']} v{plan['version']}")
    ev = item["evaluation"]
    if reviewer_role not in {r["role"] for r in ev["reviewers"] if r.get("mode") != "informed"}:
        raise AccessDenied(f"{module_id} must be assessed by {[r['role'] for r in ev['reviewers']]}, not {reviewer_role}")
    rubric = next(r for r in lake.reference("rubrics") if r["rubric_id"] == ev["rubric_id"])
    weighted, passed = score(rubric, scores)
    result = contract(EvaluationResult, {
        "plan_id": plan["plan_id"], "version": plan["version"], "module_id": module_id,
        "rubric_id": ev["rubric_id"], "rubric_version": ev["rubric_version"], "scores": scores,
        "weighted_score": weighted, "pass_threshold": ev["pass_threshold"], "passed": passed,
        "reviewer_role": reviewer_role, "reviewer_id": reviewer_id, "comment": comment,
        "skills_demonstrated": dict(item["skills"]) if passed else {},
        "next_step": "signed off" if passed else f"remediation proposal: {ev['on_fail']}",
    })
    oltp.record_evaluation(result)
    log.audit("evaluation", actor=f"{reviewer_role}:{reviewer_id}", subject=f"{plan['plan_id']}:{module_id}",
              passed=passed, weighted_score=weighted)
    log.event(STAGE, "evaluation recorded", plan=plan["plan_id"], module=module_id, passed=passed, score=weighted)
    return result


def skill_lift(employee_key: str) -> dict:
    plan = plans.active(employee_key)
    if plan is None:
        raise EvaluationError(f"no active plan for {employee_key}")
    baseline = lake.features(employee_key)["features"]["current_levels"]
    results = oltp.evaluation_results(plan["plan_id"])
    latest = {}
    for r in results:                                  # latest result per module wins
        latest[r["module_id"]] = r
    after = dict(baseline)
    for r in latest.values():
        for s, lvl in r["skills_demonstrated"].items():
            after[s] = max(after.get(s, 0), lvl)
    per_skill = {s: {"baseline": baseline.get(s, 0), "after": a} for s, a in sorted(after.items())
                 if a != baseline.get(s, 0)}
    return contract(SkillLift, {
        "employee_key": employee_key, "plan_id": plan["plan_id"], "modules_total": len(plan["items"]),
        "modules_evaluated": len(latest), "modules_passed": sum(1 for r in latest.values() if r["passed"]),
        "lift_points": sum(v["after"] - v["baseline"] for v in per_skill.values()),
        "per_skill": per_skill, "results": results,
    })


def replay_samples() -> list[dict]:
    """Record the sample evaluation results in data/synthetic/evaluations (demo / evidence runs)."""
    from skillpath.core import settings
    from skillpath.core.io import read_json
    out = []
    for p in sorted((settings.paths().source / "evaluations").glob("*.json")):
        r = read_json(p)
        key = oltp.key_for_employee(r["employee_id"])
        res = record(key, r["module_id"], r["reviewer_role"], r["reviewer_id"], r["scores"], r.get("comment", ""))
        out.append({"plan": res["plan_id"], "module": res["module_id"], "passed": res["passed"],
                    "score": res["weighted_score"]})
    return out
