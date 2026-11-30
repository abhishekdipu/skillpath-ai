"""Raw incoming record schemas (Bronze payloads) - used by the quality gates for schema validation."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field




class Feedback(BaseModel):
    model_config = ConfigDict(extra="allow")
    date: date
    skill: str
    rating: int = Field(ge=0, le=5)


class Resume(BaseModel):
    model_config = ConfigDict(extra="allow")
    years_experience: float = Field(ge=0, le=60)
    summary: str = ""
    skills: dict[str, int]


class Notes(BaseModel):
    model_config = ConfigDict(extra="allow")
    date: date
    text: str


class Assessment(BaseModel):
    model_config = ConfigDict(extra="allow")
    date: date
    skills: dict[str, int]


class Appraisal(BaseModel):
    model_config = ConfigDict(extra="allow")
    cycle: str
    date: date
    rating: float = Field(ge=0, le=5)


class Assignment(BaseModel):
    model_config = ConfigDict(extra="allow")
    assignment_id: str
    start_date: date
    deadline: date
    target_stack: dict[str, int]
    brief_text: str = ""


class Profile(BaseModel):
    """Shared envelope for all three tracks. Track-specific mandatory fields are enforced by rules.yaml."""

    model_config = ConfigDict(extra="allow")
    record_id: str
    employee_id: str
    track: Literal["onboarding", "promotion", "poc_shift"]
    as_of_date: date
    manager_id: str | None = None
    join_date: date | None = None
    target_role_id: str | None = None
    target_jd_version: str | None = None
    resume: Resume | None = None
    interview_feedback: list[Feedback] | None = None
    week1_notes: Notes | None = None
    competency_assessment: Assessment | None = None
    appraisals: list[Appraisal] | None = None
    feedback_360: list[Feedback] | None = None
    current_stack: dict[str, int] | None = None
    assignment: Assignment | None = None


def level_range_errors(skills: dict[str, int] | None, where: str) -> list[str]:
    return [f"{where}.{s}={v} outside 0..5" for s, v in (skills or {}).items() if not 0 <= v <= 5]
