"""Stage 3 - Load Silver into the serving layers: OLAP (DuckDB), Vector store, OLTP (SQLite)."""

from __future__ import annotations

from skillpath import config
from skillpath.common import log
from skillpath.common.io import read_json
from skillpath.storage import oltp, olap
from skillpath.storage.vector import VectorStore

STAGE = "storage"


def silver_profiles() -> list[dict]:
    return [read_json(p) for p in sorted((config.SILVER / "profiles").glob("*.json"))]


def reference(name: str):
    return read_json(config.SILVER / "reference" / f"{name}.json")


def run(gate_result: dict) -> dict:
    run_id = log.run_id()
    oltp.upsert_vault(gate_result["vault"])

    modules, jds, rubrics = reference("modules"), reference("jds"), reference("rubrics")
    cat_ver = reference("catalogue_version")["version"]
    profiles = silver_profiles()
    olap.load_reference(modules, jds, cat_ver)
    olap.load_profiles(profiles, run_id)
    olap.load_quality(gate_result["report"], run_id)

    vs = VectorStore()
    for j in jds:
        if j["status"] == "current":
            vs.add(f"JD:{j['role_id']}:{j['version']}", f"{j['title']}. {j['text']}", {"kind": "jd", "role_id": j["role_id"]})
    for r in rubrics:
        vs.add(f"RUBRIC:{r['rubric_id']}:{r['version']}", f"{r['evaluation_type']} {r['description']} " +
               " ".join(c["name"] for c in r["criteria"]), {"kind": "rubric"})
    for m in modules:
        vs.add(f"MODULE:{m['module_id']}", f"{m['title']}. {m['eval_task']} " + " ".join(m["skills"]), {"kind": "module"})
    for p in sorted((config.SILVER / "adhoc").glob("*.json")):
        d = read_json(p)
        vs.add(f"DOC:{d['doc_id']}", d["text"], {"kind": d["doc_type"], "employee_key": d["employee_key"]})
    vs.build()
    vs.save()

    summary = {"profiles": len(profiles), "modules": len(modules), "vector_docs": len(vs.docs)}
    log.event(STAGE, "serving layers loaded", **summary)
    return summary
