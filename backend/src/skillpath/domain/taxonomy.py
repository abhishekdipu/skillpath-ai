"""Skill taxonomy + rule-based extraction of skills/responsibilities from free text."""

from __future__ import annotations

import re
from functools import lru_cache

from skillpath.core import settings
from skillpath.core.io import read_json


@lru_cache
def taxonomy() -> dict:
    return read_json(settings.paths().source / "catalogue" / "skills.json")


def skill_ids() -> set[str]:
    return set(taxonomy()["skills"])


def label(skill: str) -> str:
    return taxonomy()["skills"].get(skill, {}).get("label", skill)


def _patterns() -> list[tuple[str, re.Pattern]]:
    pats = []
    for sid, meta in taxonomy()["skills"].items():
        for syn in meta["synonyms"]:
            pats.append((sid, re.compile(rf"(?<![a-z]){re.escape(syn.lower())}(?![a-z])")))
    return pats


def extract_requirements(text: str, source: str, record_id: str) -> list[dict]:
    """Return one extraction per (line, skill) with provenance and an ownership flag.

    This is the pluggable parser. A production build could swap in an LLM extractor that returns
    the same structure; the provenance contract stays identical.
    """
    rules = settings.rules()["unsaid_requirements"]
    own_kw = [k.lower() for k in rules["ownership_keywords"]]
    out: list[dict] = []
    for line_no, raw in enumerate(text.splitlines(), start=1):
        line = raw.lower()
        if not line.strip():
            continue
        found = {sid for sid, pat in _patterns() if pat.search(line)}
        owned = any(re.search(rf"(?<![a-z]){re.escape(k)}(?![a-z])", line) for k in own_kw)
        for sid in sorted(found):
            out.append({
                "skill": sid,
                "level": rules["ownership_level"] if owned else rules["default_level"],
                "ownership": owned,
                "evidence": raw.strip()[:200],
                "provenance": {"source": source, "record_id": record_id, "line": line_no, "extractor": "rules"},
            })
    return out


def unknown_term_ratio(text: str) -> float:
    """Share of capitalised / tech-looking tokens not covered by the taxonomy (drift signal)."""
    noise = {"IST", "PII", "KT", "JD", "TL", "POC", "PR", "PRS", "IT", "HR", "RB", "REST", "GENAI"}
    tokens = [t for t in re.findall(r"\b(?:[A-Z]{2,}[A-Za-z0-9]*|[A-Z][a-z]+[A-Z][A-Za-z0-9]*)\b", text)
              if t.upper() not in noise and not t.endswith("_MASKED")]
    if not tokens:
        return 0.0
    known = {w.lower() for meta in taxonomy()["skills"].values()
             for phrase in meta["synonyms"] + [meta["label"]] for w in re.split(r"[\s/()-]+", phrase) if w}
    unknown = [t for t in tokens if t.lower() not in known]
    return round(len(unknown) / len(tokens), 3)
