"""Parsing + reconciliation of unstructured inputs (Week-1 notes, KT docs, meeting notes, PoC briefs).

Free text is (1) PII-masked, (2) parsed into skill requirements with line-level provenance,
(3) reconciled against the formal baseline (JD or assignment target stack):
    - skill in baseline           -> "confirmed" (formal requirement corroborated)
    - skill NOT in baseline       -> "unsaid"    (informal expectation the JD does not capture)
"""

from __future__ import annotations

from skillpath.common.taxonomy import extract_requirements


def reconcile(extractions: list[dict], baseline: dict[str, int]) -> dict:
    confirmed: dict[str, dict] = {}
    unsaid: dict[str, dict] = {}
    for ex in extractions:
        bucket = confirmed if ex["skill"] in baseline else unsaid
        cur = bucket.setdefault(ex["skill"], {"skill": ex["skill"], "level": 0, "provenance": [], "evidence": []})
        cur["level"] = max(cur["level"], ex["level"])
        cur["provenance"].append(ex["provenance"])
        cur["evidence"].append(ex["evidence"])
    for s, v in confirmed.items():
        v["formal_level"] = baseline[s]
    return {"confirmed": sorted(confirmed.values(), key=lambda x: x["skill"]),
            "unsaid": sorted(unsaid.values(), key=lambda x: x["skill"])}


def parse_text(text: str, source: str, record_id: str, baseline: dict[str, int]) -> dict:
    return reconcile(extract_requirements(text, source, record_id), baseline)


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
