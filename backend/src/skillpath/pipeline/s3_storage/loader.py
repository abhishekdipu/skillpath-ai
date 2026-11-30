"""Stage 3 - Load Silver into the serving layers: OLAP (DuckDB), Vector store, OLTP (SQLite)."""

from __future__ import annotations

from skillpath.core import log
from skillpath.stores import lake, olap
from skillpath.stores.vector import ChromaStore, VectorStore, configured_backend

STAGE = "storage"


def run() -> dict:
    run_id = log.run_id()
    modules, jds, rubrics = lake.reference("modules"), lake.reference("jds"), lake.reference("rubrics")
    profiles = lake.profiles()
    olap.load_reference(modules, jds, lake.reference("catalogue_version")["version"])
    olap.load_profiles(profiles, run_id)
    olap.load_quality(lake.gate_report(), run_id)

    entries: list[tuple[str, str, dict]] = []
    for j in jds:
        if j["status"] == "current":
            entries.append((f"JD:{j['role_id']}:{j['version']}", f"{j['title']}. {j['text']}", {"kind": "jd", "role_id": j["role_id"]}))
    for r in rubrics:
        entries.append((f"RUBRIC:{r['rubric_id']}:{r['version']}", f"{r['evaluation_type']} {r['description']} " +
                        " ".join(c["name"] for c in r["criteria"]), {"kind": "rubric"}))
    for m in modules:
        entries.append((f"MODULE:{m['module_id']}", f"{m['title']}. {m['eval_task']} " + " ".join(m["skills"]), {"kind": "module"}))
    for d in lake.adhoc_docs():
        entries.append((f"DOC:{d['doc_id']}", d["text"], {"kind": d["doc_type"], "employee_key": d["employee_key"]}))

    vs = VectorStore()                      # deterministic TF-IDF index: always built (DVC-tracked, fallback)
    for e in entries:
        vs.add(*e)
    vs.build()
    vs.save()

    backend = "tfidf"
    if configured_backend() == "chroma":   # dense embeddings (optional `vector` extra)
        try:
            cs = ChromaStore()
            for e in entries:
                cs.add(*e)
            cs.build()
            backend = "tfidf+chroma"
        except Exception as exc:
            log.event(STAGE, "chroma unavailable - TF-IDF only", level="WARN", error=str(exc))
    summary = {"profiles": len(profiles), "modules": len(modules), "vector_docs": len(vs.docs), "vector_backend": backend}
    log.event(STAGE, "serving layers loaded", **summary)
    return summary
