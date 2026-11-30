"""Parsing + reconciliation of unstructured inputs (Week-1 notes, KT docs, meeting notes, PoC briefs).

Free text is (1) PII-masked, (2) parsed into skill requirements with line-level provenance,
(3) reconciled against the formal baseline (JD or assignment target stack):
    - skill in baseline           -> "confirmed" (formal requirement corroborated)
    - skill NOT in baseline       -> "unsaid"    (informal expectation the JD does not capture)
"""

from __future__ import annotations

from skillpath.domain.taxonomy import extract_requirements
from skillpath.pipeline.s2_quality_gates import llm_extractor


def reconcile(extractions: list[dict], baseline: dict[str, int]) -> dict:
    confirmed: dict[str, dict] = {}
    unsaid: dict[str, dict] = {}
    for ex in extractions:
        bucket = confirmed if ex["skill"] in baseline else unsaid
        cur = bucket.setdefault(ex["skill"], {"skill": ex["skill"], "level": 0, "provenance": [], "evidence": []})
        cur["level"] = max(cur["level"], ex["level"])
        cur["provenance"].append(ex["provenance"])
        cur["evidence"].append(ex["evidence"])
        cur["needs_human_review"] = cur.get("needs_human_review", False) or ex["provenance"].get("extractor") == "llm"
    for s, v in confirmed.items():
        v["formal_level"] = baseline[s]
    return {"confirmed": sorted(confirmed.values(), key=lambda x: x["skill"]),
            "unsaid": sorted(unsaid.values(), key=lambda x: x["skill"])}


def parse_text(text: str, source: str, record_id: str, baseline: dict[str, int]) -> dict:
    """Rule-based extraction always; the optional LLM extractor only ADDS (skill, line) findings the rules missed."""
    found = extract_requirements(text, source, record_id)
    if llm_extractor.enabled():
        seen = {(x["skill"], x["provenance"]["line"]) for x in found}
        found += [x for x in llm_extractor.extract(text, source, record_id)
                  if (x["skill"], x["provenance"]["line"]) not in seen]
    return reconcile(found, baseline)


def merge(*parts: dict) -> dict:
    """Merge several reconcile() outputs (e.g. Week-1 notes + KT doc + meeting notes)."""
    allx: list[dict] = []
    for p in parts:
        for bucket in ("confirmed", "unsaid"):
            for item in p[bucket]:
                for prov, ev in zip(item["provenance"], item["evidence"]):
                    allx.append({"skill": item["skill"], "level": item["level"], "provenance": prov, "evidence": ev})
    baseline = {i["skill"]: i["formal_level"] for p in parts for i in p["confirmed"]}
    return reconcile(allx, baseline)
