"""Catalogue & role logic (pure, no I/O): JD lookup, formal skill baselines, gap -> module selection with
prerequisite closure, topological ordering.

Selection depends ONLY on skill requirements and current levels - never on schedule, shift pattern or
leave (fairness: capacity changes dates, not content).
"""

from __future__ import annotations

import heapq

from skillpath.domain.enums import Track


def current_jd(jds: list[dict], role_id: str) -> dict:
    return next(j for j in jds if j["role_id"] == role_id and j["status"] == "current")


def jd_version(jds: list[dict], role_id: str, version: str) -> dict:
    return next(j for j in jds if j["role_id"] == role_id and j["version"] == version)


def formal_baseline(track: str, jds: list[dict], target_role_id: str | None = None,
                    jd_ver: str | None = None, assignment: dict | None = None) -> dict[str, int]:
    """The formal requirement set: the assignment's target stack (PoC) or the pinned JD version (else current)."""
    if track == Track.POC_SHIFT:
        return dict(assignment["target_stack"])
    jd = jd_version(jds, target_role_id, jd_ver) if jd_ver else current_jd(jds, target_role_id)
    return dict(jd["required_skills"])


def _satisfied(module: dict, levels: dict[str, int]) -> bool:
    return all(levels.get(s, 0) >= lvl for s, lvl in module["skills"].items())


def select_modules(requirements: dict[str, int], levels: dict[str, int], modules: list[dict]) -> dict[str, dict]:
    """Return {module_id: {"reason": ..., "skills": [...]}} covering every gap where possible."""
    by_id = {m["module_id"]: m for m in modules}
    covered = dict(levels)
    selected: dict[str, dict] = {}
    gaps = {s: need - levels.get(s, 0) for s, need in requirements.items() if need > levels.get(s, 0)}

    for skill in sorted(gaps, key=lambda s: (-gaps[s], s)):
        need = requirements[skill]
        cands = sorted((m for m in modules if skill in m["skills"] and m["skills"][skill] > levels.get(skill, 0)),
                       key=lambda m: (m["skills"][skill], m["module_id"]))
        for m in cands:
            if covered.get(skill, 0) >= need:
                break
            if m["module_id"] not in selected:
                selected[m["module_id"]] = {"reason": f"gap:{skill} ({levels.get(skill, 0)}->{need})", "gap": gaps[skill]}
                for s, lvl in m["skills"].items():
                    covered[s] = max(covered.get(s, 0), lvl)
            else:
                selected[m["module_id"]]["reason"] += f", gap:{skill}"

    # prerequisite closure (skip prerequisites the learner already satisfies)
    stack = list(selected)
    while stack:
        mid = stack.pop()
        for p in by_id[mid]["prerequisites"]:
            if p in selected or _satisfied(by_id[p], levels):
                continue
            selected[p] = {"reason": f"prerequisite of {mid}", "gap": selected[mid]["gap"]}
            stack.append(p)
    uncovered = [s for s in gaps if covered.get(s, 0) < requirements[s]]
    for s in uncovered:
        selected.setdefault("_uncovered", {"reason": "no catalogue module reaches required level", "skills": []})
        selected["_uncovered"]["skills"].append(s)
    return selected


def topo_order(selected_ids: list[str], modules: list[dict], priority: dict[str, float]) -> list[str]:
    """Kahn's algorithm restricted to the selected set; ties broken by higher gap priority, then id."""
    by_id = {m["module_id"]: m for m in modules}
    sel = set(selected_ids)
    indeg = {m: sum(1 for p in by_id[m]["prerequisites"] if p in sel) for m in sel}
    children: dict[str, list[str]] = {m: [] for m in sel}
    for m in sel:
        for p in by_id[m]["prerequisites"]:
            if p in sel:
                children[p].append(m)
    heap = [(-priority.get(m, 0), m) for m in sel if indeg[m] == 0]
    heapq.heapify(heap)
    order = []
    while heap:
        _, m = heapq.heappop(heap)
        order.append(m)
        for c in children[m]:
            indeg[c] -= 1
            if indeg[c] == 0:
                heapq.heappush(heap, (-priority.get(c, 0), c))
    if len(order) != len(sel):
        raise ValueError("prerequisite cycle among selected modules")
    return order


def prerequisite_depth(selected_ids: list[str], modules: list[dict]) -> int:
    by_id = {m["module_id"]: m for m in modules}
    sel = set(selected_ids)
    memo: dict[str, int] = {}

    def depth(m: str) -> int:
        if m not in memo:
            memo[m] = 1 + max((depth(p) for p in by_id[m]["prerequisites"] if p in sel), default=0)
        return memo[m]

    return max((depth(m) for m in sel), default=0)
