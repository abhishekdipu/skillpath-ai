"""PII detection & masking (DPDP: data minimisation) + pseudonymisation."""

from __future__ import annotations

import hashlib
import re

from skillpath.core import settings

# Order matters: Aadhaar before phone so 12-digit IDs are not half-matched as phones.
PII_PATTERNS: list[tuple[str, re.Pattern]] = [
    ("EMAIL",   re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
    ("AADHAAR", re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b")),
    ("PAN",     re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")),
    ("PHONE",   re.compile(r"(?:\+91[\s-]?)?\b[6-9]\d{4}[\s-]?\d{5}\b")),
]

DIRECT_IDENTIFIERS = ("full_name", "email", "phone")


def mask_text(text: str) -> tuple[str, list[str]]:
    """Replace PII in free text with typed placeholders. Returns (masked_text, found_types)."""
    found: list[str] = []
    for kind, pat in PII_PATTERNS:
        if pat.search(text):
            found.append(kind)
            text = pat.sub(f"[{kind}_MASKED]", text)
    return text, found


def mask_obj(obj, path: str = "") -> tuple[object, list[dict]]:
    """Recursively mask every string inside a JSON-like object."""
    hits: list[dict] = []
    if isinstance(obj, str):
        masked, kinds = mask_text(obj)
        if kinds:
            hits.append({"path": path, "types": kinds})
        return masked, hits
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            out[k], h = mask_obj(v, f"{path}.{k}" if path else k)
            hits += h
        return out, hits
    if isinstance(obj, list):
        out_l = []
        for i, v in enumerate(obj):
            m, h = mask_obj(v, f"{path}[{i}]")
            out_l.append(m)
            hits += h
        return out_l, hits
    return obj, hits


def pseudonym(employee_id: str) -> str:
    digest = hashlib.sha256(f"{settings.salt()}:{employee_id}".encode()).hexdigest()
    return f"EK-{digest[:10]}"


def mask_names(obj, full_name: str | None):
    """Mask the data principal's own name tokens wherever they appear in free text."""
    if not full_name:
        return obj
    tokens = [t for t in re.split(r"\s+", full_name) if len(t) > 2]
    pat = re.compile(r"\b(" + "|".join(map(re.escape, tokens)) + r")\b", re.IGNORECASE)

    def walk(o):
        if isinstance(o, str):
            return pat.sub("[NAME_MASKED]", o)
        if isinstance(o, dict):
            return {k: walk(v) for k, v in o.items()}
        if isinstance(o, list):
            return [walk(v) for v in o]
        return o

    return walk(obj)


# Common words that also occur as name tokens; never masked on their own (full names still are).
_NAME_STOPWORDS = {"test", "candidate", "team", "will", "may", "mark", "bill", "grace", "hope", "joy", "rose", "sky",
                   "victor", "frank", "case", "new", "lead", "owner"}


def mask_people(obj, names: list[str]):
    """Mask OTHER people named in free text (colleagues, previous owners, stakeholders) as [PERSON_MASKED].

    Full names match case-insensitively; single name tokens (>= 3 chars, not common words) match only when
    capitalised, so ordinary lower-case words are left alone. `names` comes from the HR staff directory plus
    every employee in the batch.
    """
    full = sorted({n.strip() for n in names if n and " " in n.strip()}, key=len, reverse=True)
    tokens = sorted({t for n in names if n for t in re.split(r"\s+", n.strip())
                     if len(t) >= 3 and t.lower() not in _NAME_STOPWORDS}, key=len, reverse=True)
    if not full and not tokens:
        return obj
    pat_full = re.compile(r"\b(" + "|".join(map(re.escape, full)) + r")\b", re.IGNORECASE) if full else None
    pat_tok = re.compile(r"\b(" + "|".join(map(re.escape, tokens)) + r")\b") if tokens else None

    def walk(o):
        if isinstance(o, str):
            if pat_full:
                o = pat_full.sub("[PERSON_MASKED]", o)
            return pat_tok.sub("[PERSON_MASKED]", o) if pat_tok else o
        if isinstance(o, dict):
            return {k: walk(v) for k, v in o.items()}
        if isinstance(o, list):
            return [walk(v) for v in o]
        return o

    return walk(obj)
