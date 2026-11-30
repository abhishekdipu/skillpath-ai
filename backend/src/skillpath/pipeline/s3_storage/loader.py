"""Stage 3 - Load Silver into the serving layers: OLAP (DuckDB), Vector store, OLTP (SQLite)."""

from __future__ import annotations

from skillpath.core import log
from skillpath.stores import lake, olap
from skillpath.stores.vector import VectorStore

STAGE = "storage"


def run() -> dict:
    run_id = log.run_id()
    modules, jds, rubrics = lake.reference("modules"), lake.reference("jds"), lake.reference("rubrics")
    profiles = lake.profiles()
    olap.load_reference(modules, jds, lake.reference("catalogue_version")["version"])
    olap.load_profiles(profiles, run_id)
    olap.load_quality(lake.gate_report(), run_id)

    vs = VectorStore()
    for j in jds:
        if j["status"] == "current":
            vs.add(f"JD:{j['role_id']}:{j['version']}", f"{j['title']}. {j['text']}", {"kind": "jd", "role_id": j["role_id"]})
    for r in rubrics:
        vs.add(f"RUBRIC:{r['rubric_id']}:{r['version']}", f"{r['evaluation_type']} {r['description']} " +
               " ".join(c["name"] for c in r["criteria"]), {"kind": "rubric"})
    for m in modules:
        vs.add(f"MODULE:{m['module_id']}", f"{m['title']}. {m['eval_task']} " + " ".join(m["skills"]), {"kind": "module"})
    for d in lake.adhoc_docs():
        vs.add(f"DOC:{d['doc_id']}", d["text"], {"kind": d["doc_type"], "employee_key": d["employee_key"]})
    vs.build()
    vs.save()

    summary = {"profiles": len(profiles), "modules": len(modules), "vector_docs": len(vs.docs)}
    log.event(STAGE, "serving layers loaded", **summary)
    return summary
