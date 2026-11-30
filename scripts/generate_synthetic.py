"""Deterministic synthetic-population generator (seed 42).

Adds ~20 realistic employees across the three tracks on top of the four hand-written showcase cases,
so fairness-parity and drift statistics are meaningful. Includes:
  * shift-pattern / leave variety (protected attributes for the fairness audit)
  * two employees with NO capacity feed (exercises the WARN + fallback path)
  * one superseded-JD onboarding record (exercises WARN + re-pin)
  * two extra malformed records (unknown JD version + out-of-range rating; deadline before start)

Usage:  uv run python scripts/generate_synthetic.py      (re-running gives identical files)
"""

from __future__ import annotations

import json
import random
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "synthetic"
rng = random.Random(42)

FIRST = ["Aarav", "Diya", "Kabir", "Ananya", "Vihaan", "Isha", "Arjun", "Sneha", "Rohan", "Kavya", "Nikhil",
         "Pooja", "Siddharth", "Tanvi", "Aditya", "Neha", "Varun", "Ritika", "Manav", "Shreya", "Karan", "Aisha"]
LAST = ["Sharma", "Iyengar", "Kulkarni", "Nair", "Banerjee", "Reddy", "Joshi", "Chatterjee", "Pillai", "Desai",
        "Malhotra", "Gupta", "Bhatt", "Fernandes", "Saxena", "Kapoor", "Verma", "Mishra", "Hegde", "Rao"]

DE_JD = {"python": 3, "sql": 4, "airflow": 3, "spark": 3, "git": 3, "data_modeling": 3, "observability": 2}
TL_JD = {"java": 4, "system_design": 4, "code_review": 4, "mentoring": 3, "stakeholder_mgmt": 3, "project_planning": 3}
POC_STACKS = {
    "GenAI document assistant on Amazon Bedrock with RAG and a REST API":
        {"python": 3, "aws_fundamentals": 3, "aws_bedrock": 3, "prompt_engineering": 3, "rag": 3, "api_design": 3},
    "Data-platform migration PoC: Spark + Airflow + dbt on AWS":
        {"spark": 3, "airflow": 3, "dbt": 3, "aws_fundamentals": 3, "python": 3},
}
UNSAID = [
    "Not in the JD, but {first} will own the nightly SSIS legacy ETL job for the Finance team.",
    "{first} joins the on-call rotation from week 3 and must follow the incident runbook.",
    "Stakeholders informally expect a status update every Monday morning.",
    "The team expects dbt models for the reporting mart, which the JD does not mention.",
    "Must be comfortable with Grafana dashboards and alerts from day one.",
    "Team uses trunk-based Git with mandatory pull request reviews.",
]
AS_OF = date(2026, 11, 30)
used_names: set[str] = set()


def name() -> tuple[str, str]:
    while True:
        f, l = rng.choice(FIRST), rng.choice(LAST)
        if f"{f} {l}" not in used_names:
            used_names.add(f"{f} {l}")
            return f, l


def contact(f: str, l: str, i: int) -> dict:
    return {"full_name": f"{f} {l}", "email": f"{f.lower()}.{l.lower()}@example.com",
            "phone": f"+91 9{rng.randint(1000, 9999)} {rng.randint(10000, 99999)}"}


def d(x: date) -> str:
    return x.isoformat()


def onboarding(i: int, superseded: bool = False) -> dict:
    f, l = name()
    join = AS_OF - timedelta(days=rng.randint(5, 9))
    skills = {s: max(0, min(5, lvl + rng.randint(-3, 1))) for s, lvl in DE_JD.items()}
    fb_skills = rng.sample(list(DE_JD), 3)
    feedback = []
    for s in fb_skills:
        r = max(0, min(5, skills[s] + rng.choice([-1, 0, 0, 1])))
        feedback.append({"reviewer_id": f"INT-{rng.randint(10, 40)}", "date": d(join - timedelta(days=30)),
                         "skill": s, "rating": r, "type": "positive" if r >= 3 else "improvement",
                         "comment": "Solid." if r >= 3 else "Needs practice."})
    lines = rng.sample(UNSAID, rng.randint(1, 3))
    return {"record_id": f"REC-{i}", "employee_id": f"E{i}", "track": "onboarding", **contact(f, l, i),
            "as_of_date": d(AS_OF), "join_date": d(join), "target_role_id": "ROLE-DE-II",
            "target_jd_version": "v2" if superseded else "v3", "manager_id": f"MGR-{rng.randint(20, 29)}",
            "mentor_id": f"MEN-{rng.randint(1, 15):02d}",
            "resume": {"years_experience": rng.randint(1, 6), "summary": "Data engineer with pipeline experience.",
                       "skills": skills},
            "interview_feedback": feedback,
            "week1_notes": {"author_role": "reporting_manager", "date": d(join + timedelta(days=4)),
                            "text": "Week-1 check-in.\n" + "\n".join(x.format(first=f) for x in lines)}}


def promotion(i: int) -> dict:
    f, l = name()
    comp = {s: max(1, min(5, lvl + rng.randint(-2, 1))) for s, lvl in TL_JD.items()}
    comp |= {"spring_boot": rng.randint(3, 5), "sql": rng.randint(2, 4)}
    fb = [{"from_role": rng.choice(["peer", "junior", "product"]), "date": "2026-09-1" + str(rng.randint(0, 9)),
           "skill": s, "rating": max(1, min(5, comp[s] + rng.choice([-1, 0, 0, 1]))), "comment": "360 pulse."}
          for s in rng.sample(list(TL_JD), 3)]
    r1 = rng.choice([3.0, 3.5, 4.0])
    return {"record_id": f"REC-{i}", "employee_id": f"E{i}", "track": "promotion", **contact(f, l, i),
            "as_of_date": d(AS_OF), "current_role_id": "ROLE-SDE-III", "target_role_id": "ROLE-TL",
            "target_jd_version": "v2", "manager_id": f"MGR-{rng.randint(30, 39)}", "mentor_id": f"MEN-{rng.randint(1, 15):02d}",
            "competency_assessment": {"assessed_by": "reporting_manager", "date": "2026-10-15", "skills": comp},
            "appraisals": [{"cycle": "FY2024", "date": "2025-03-31", "rating": r1, "strengths": ["delivery"], "improvements": ["planning"]},
                           {"cycle": "FY2025", "date": "2026-03-31", "rating": min(5.0, r1 + rng.choice([0, 0.5])),
                            "strengths": ["ownership"], "improvements": ["stakeholder communication"]}],
            "feedback_360": fb,
            "promotion_committee_notes": "Committee review pending."}


def poc(i: int) -> dict:
    f, l = name()
    title, stack = rng.choice(list(POC_STACKS.items()))
    current = {"java": rng.randint(2, 5), "spring_boot": rng.randint(2, 4), "sql": rng.randint(2, 4),
               "git": 3, "python": rng.randint(0, 3), "aws_fundamentals": rng.randint(0, 2)}
    start = date(2026, 12, 7)
    return {"record_id": f"REC-{i}", "employee_id": f"E{i}", "track": "poc_shift", **contact(f, l, i),
            "as_of_date": d(AS_OF), "current_role_id": "ROLE-SDE-II", "manager_id": f"MGR-{rng.randint(40, 49)}",
            "poc_manager_id": f"POC-MGR-{rng.randint(1, 9):02d}", "current_stack": current,
            "assignment": {"assignment_id": f"POC-{i}", "type": rng.choice(["poc", "secondment", "short_project"]),
                           "title": title, "start_date": d(start),
                           "deadline": d(start + timedelta(weeks=rng.randint(7, 12))),
                           "target_stack": stack, "brief_text": title + "."}}


def capacity(emp: dict) -> dict:
    cal = []
    if rng.random() < 0.4:
        s = date(2026, 12, rng.randint(14, 24))
        cal.append({"type": "approved_leave", "start": d(s), "end": d(s + timedelta(days=rng.randint(3, 9))),
                    "hours_per_week": 0, "source": "HRMS"})
    rotational = rng.random() < 0.35
    if rotational:
        s = date(2027, 1, rng.randint(4, 18))
        cal.append({"type": "shift_duty", "start": d(s), "end": d(s + timedelta(days=6)), "hours_per_week": 2,
                    "source": "roster"})
    return {"employee_id": emp["employee_id"], "baseline_learning_hours_per_week": rng.choice([4, 5, 6, 8]),
            "shift_pattern": "rotational" if rotational else "general", "calendar": cal}


def main() -> None:
    people = ([onboarding(5001 + k) for k in range(7)] + [onboarding(5008, superseded=True)]
              + [promotion(5101 + k) for k in range(6)] + [poc(5201 + k) for k in range(4)])
    bad1 = promotion(5901)
    bad1["target_jd_version"] = "v9"                       # unknown JD version
    bad1["feedback_360"][0]["rating"] = 6                  # out of range
    bad2 = poc(5902)
    bad2["assignment"]["deadline"] = "2026-11-01"          # deadline before start
    people += [bad1, bad2]

    prof_dir = OUT / "profiles"
    for old in prof_dir.glob("gen_*.json"):
        old.unlink()
    for p in people:
        (prof_dir / f"gen_{p['employee_id']}_{p['track']}.json").write_text(json.dumps(p, indent=2) + "\n")

    no_feed = {"E5006", "E5104"}                           # missing HRMS feed -> WARN + fallback
    caps = [capacity(p) for p in people if p["employee_id"] not in no_feed]
    (OUT / "schedules" / "capacity_generated.json").write_text(json.dumps(
        {"feed": "hrms_capacity_feed", "extracted_at": "2026-11-30T06:00:00Z", "employees": caps}, indent=2) + "\n")
    print(f"wrote {len(people)} generated profiles, {len(caps)} capacity rows")


if __name__ == "__main__":
    main()
