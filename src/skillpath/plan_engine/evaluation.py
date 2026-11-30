"""Post-training evaluation criteria attached to every module."""

from __future__ import annotations


def reviewers_for(rubric: dict, module: dict, profile: dict, sme_dir: dict) -> list[dict]:
    primary_skill = next(iter(module["skills"]))
    sme = {"role": "sme_assessor", "id": sme_dir.get(primary_skill, "SME-POOL")}
    role = rubric["reviewer_role"]
    if role == "sme":
        out = [sme]
    elif role == "manager_and_mentor":
        out = [{"role": "reporting_manager", "id": profile.get("manager_id")},
               {"role": "mentor", "id": profile.get("mentor_id") or "MENTOR-POOL"}]
    else:  # poc_manager
        out = [{"role": "poc_manager", "id": profile.get("poc_manager_id") or profile.get("manager_id")}, sme]
    if profile["track"] == "poc_shift" and all(r["role"] != "poc_manager" for r in out):
        out.append({"role": "poc_manager", "id": profile.get("poc_manager_id"), "mode": "informed"})
    return out


def build_evaluation(module: dict, rubric: dict, profile: dict, sme_dir: dict, checkpoint: str) -> dict:
    return {
        "evaluation_type": rubric["evaluation_type"],
        "task": module["eval_task"],
        "rubric_id": rubric["rubric_id"],
        "rubric_version": rubric["version"],
        "criteria": rubric["criteria"],
        "pass_threshold": rubric["pass_threshold"],
        "reviewers": reviewers_for(rubric, module, profile, sme_dir),
        "sign_off_required": True,
        "checkpoint_date": checkpoint,
        "on_fail": "reviewer records gaps; L&D partner proposes remediation - no automated pass/fail on probation",
        "status": "SCHEDULED",
    }
