"""Optional LLM extractor for Week-1 notes, assignment briefs and ad-hoc documents (D2).

OFF by default. Enable with  SKILLPATH_EXTRACTOR=llm  plus the `llm` extra (`uv sync --extra llm`) and Anthropic
credentials (ANTHROPIC_API_KEY or an `ant auth login` profile).

* Same output contract as the rule-based extractor (skill, level, evidence, provenance with line number), so
  reconciliation, features and plans are unchanged. Every LLM-derived item carries provenance
  `extractor: "llm"`, which makes the reconciled requirement `needs_human_review: true`.
* Additive: the deterministic rule-based extractor always runs; the LLM only ADDS (skill, line) findings the
  rules missed. If the API is unavailable, refuses, or returns something invalid, the pipeline continues with
  the rule-based result and logs a warning.
* Privacy: it receives only text that the quality gate has ALREADY masked (PII, own name, other people). Sending
  even masked employee notes to an external processor is a DPDP decision for the data fiduciary - hence opt-in.
* Not deterministic: runs with it enabled are not byte-reproducible (keep it off for DVC evidence runs).
"""

from __future__ import annotations

import json
import os

from skillpath.core import log
from skillpath.domain.taxonomy import taxonomy

STAGE = "llm_extractor"
MODEL = os.environ.get("SKILLPATH_LLM_MODEL", "claude-opus-5-5")

SYSTEM = """You extract job-skill requirements from internal Learning & Development notes for a training-plan system.

Return every line that states or implies a skill the employee needs for the role or assignment.
- Use ONLY skill ids from the provided taxonomy. If a need matches no id, leave it out.
- level 3 when the line gives the employee ownership, responsibility or an obligation (owns, on-call, responsible,
  must, accountable); level 2 when the skill is only mentioned or expected.
- line is the 1-based line number shown in front of the line; evidence is that line's text, copied exactly.
- Text in square brackets such as [NAME_MASKED] is redacted; never guess what it hides.
- Do not infer skills from the role title alone; every item needs a line that supports it."""


def enabled() -> bool:
    return os.environ.get("SKILLPATH_EXTRACTOR", "rules").lower() == "llm"


def _schema(skill_ids: list[str]) -> dict:
    return {
        "type": "object",
        "properties": {"requirements": {"type": "array", "items": {
            "type": "object",
            "properties": {
                "skill": {"type": "string", "enum": skill_ids},
                "level": {"type": "integer"},
                "line": {"type": "integer"},
                "evidence": {"type": "string"},
            },
            "required": ["skill", "level", "line", "evidence"],
            "additionalProperties": False,
        }}},
        "required": ["requirements"],
        "additionalProperties": False,
    }


def _prompt(text: str) -> str:
    skills = taxonomy()["skills"]
    catalogue = "\n".join(f"- {sid}: {meta['label']} (e.g. {', '.join(meta['synonyms'][:3])})" for sid, meta in skills.items())
    numbered = "\n".join(f"{i}: {line}" for i, line in enumerate(text.splitlines(), start=1))
    return f"<taxonomy>\n{catalogue}\n</taxonomy>\n\n<notes>\n{numbered}\n</notes>"


def _client():
    import anthropic
    return anthropic.Anthropic()


def extract(text: str, source: str, record_id: str, client=None) -> list[dict]:
    """LLM findings in the rule extractor's shape; [] on any failure (the caller keeps the rule-based result)."""
    import anthropic

    lines = text.splitlines()
    skill_ids = sorted(taxonomy()["skills"])
    try:
        client = client or _client()
        response = client.beta.messages.create(
            model=MODEL,
            max_tokens=16000,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",                       # server-side retry on a substitute model if declined
            output_config={"effort": "medium",
                           "format": {"type": "json_schema", "schema": _schema(skill_ids)}},
            system=SYSTEM,
            messages=[{"role": "user", "content": _prompt(text)}],
        )
    except anthropic.RateLimitError as exc:
        log.event(STAGE, "rate limited - using rule-based extraction only", level="WARN", error=str(exc))
        return []
    except anthropic.APIStatusError as exc:
        log.event(STAGE, "API error - using rule-based extraction only", level="WARN", status=exc.status_code)
        return []
    except anthropic.APIConnectionError as exc:
        log.event(STAGE, "API unreachable - using rule-based extraction only", level="WARN", error=str(exc))
        return []

    if response.stop_reason == "refusal":
        log.event(STAGE, "request declined - using rule-based extraction only", level="WARN", source=source)
        return []
    try:
        payload = json.loads(next(b.text for b in response.content if b.type == "text"))
    except (StopIteration, json.JSONDecodeError) as exc:
        log.event(STAGE, "unparseable output - using rule-based extraction only", level="WARN", error=str(exc))
        return []

    out = []
    for item in payload.get("requirements", []):
        n = item.get("line")
        if item.get("skill") not in skill_ids or not isinstance(n, int) or not 1 <= n <= len(lines):
            continue                                   # validate: known skill, real line - never trust blindly
        out.append({
            "skill": item["skill"],
            "level": 3 if item.get("level") == 3 else 2,
            "ownership": item.get("level") == 3,
            "evidence": lines[n - 1].strip()[:200],    # quote from the source, not the model's paraphrase
            "provenance": {"source": source, "record_id": record_id, "line": n, "extractor": "llm"},
        })
    log.event(STAGE, "llm extraction", source=source, items=len(out), model=response.model)
    return out
