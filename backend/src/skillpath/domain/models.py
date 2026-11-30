"""Domain contracts - typed models for every record that crosses a stage boundary or leaves the API.

* Stages validate their outputs with `contract(Model, obj)` before persisting, so a malformed Silver profile,
  plan or diff fails loudly at the producer instead of silently breaking a consumer.
* The FastAPI routers declare these as response models, so the OpenAPI schema is exact and the UI's
  TypeScript types are GENERATED from it (`make types`), never hand-copied.
* Output models forbid unknown fields: adding a field means adding it here first.

Raw incoming records (Bronze payloads) are validated separately by `domain/records.py`.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field, model_validator

from skillpath.domain.enums import (CAPACITY_EVENTS, DEADLINE_EVENTS, EventType, PlanStatus, Priority, Severity,
                                    TimelineStatus, Track)

Number = int | float  # keep ints as ints in JSON (4, not 4.0)


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid")


M = TypeVar("M", bound=BaseModel)


def contract(model: type[M], obj: dict) -> dict:
    """Validate `obj` against `model` and return its canonical JSON-ready dict."""
    return model.model_validate(obj).model_dump(mode="json")


# ------------------------------------------------------------------ quality & lineage
class Issue(Contract):
    check: str
    severity: Severity
    detail: str
    fallback: str | None = None


class Lineage(Contract):
    ingest_id: str
    source_sha256: str


class Provenance(Contract):
    source: str
    record_id: str
    line: int
    extractor: str = "rules"                      # "rules" (deterministic) or "llm" (optional, D2)


class Extraction(Contract):
    skill: str
    level: int
    provenance: list[Provenance]
    evidence: list[str]
    formal_level: int | None = None
    needs_human_review: bool = False              # true when any supporting evidence came from the LLM extractor


class Unstructured(Contract):
    confirmed: list[Extraction]
    unsaid: list[Extraction]


# ------------------------------------------------------------------ Silver
class Evidence(BaseModel):
    model_config = ConfigDict(extra="allow")  # reviewer_id / from_role / type / comment vary by source
    date: date
    skill: str
    rating: int = Field(ge=0, le=5)
    source: str


class SilverProfile(Contract):
    employee_key: str
    record_id: str
    track: Track
    as_of_date: date
    manager_id: str | None
    mentor_id: str | None
    poc_manager_id: str | None
    current_role_id: str | None
    target_role_id: str | None
    target_jd_version: str | None
    base_levels: dict[str, int]
    evidence: list[Evidence]
    appraisals: list[dict[str, Any]]
    assignment: dict[str, Any] | None
    week1_notes: dict[str, Any] | None
    restricted: dict[str, Any]
    historical_outcomes: list[dict[str, Any]]
    quality_flags: list[Issue]
    lineage: Lineage
    unstructured: Unstructured


class CalendarWindow(Contract):
    type: str
    start: date
    end: date
    hours_per_week: Number | None
    source: str | None = None
    event_id: str | None = None


class Schedule(Contract):
    employee_key: str
    baseline_learning_hours_per_week: Number
    shift_pattern: str
    calendar: list[CalendarWindow]
    fallback: bool
    schedule_version: int | None = None


# ------------------------------------------------------------------ plans
class Reviewer(Contract):
    role: str
    id: str | None
    mode: str | None = None


class Criterion(Contract):
    name: str
    weight: float


class Evaluation(Contract):
    evaluation_type: str
    task: str
    rubric_id: str
    rubric_version: str
    criteria: list[Criterion]
    pass_threshold: int
    reviewers: list[Reviewer]
    sign_off_required: bool
    checkpoint_date: date
    on_fail: str
    status: str


class PlanItem(Contract):
    seq: int
    module_id: str
    title: str
    hours: Number
    skills: dict[str, int]
    prerequisites: list[str]
    priority: Priority
    reason: str
    start_date: date
    end_date: date
    evaluation: Evaluation


class GapSummary(Contract):
    jd_match_score: float
    skill_gaps: dict[str, int]
    unsaid_skills: list[str]
    requirement_source: dict[str, str]
    uncovered_skills: list[str]


class Capacity(Contract):
    baseline_hours_per_week: Number
    calendar: list[CalendarWindow]
    fallback_used: bool


class Reference(Contract):
    doc_id: str
    score: float
    metadata: dict[str, str | None]


class Versions(Contract):
    rules: str
    features: str
    catalogue: str
    rubrics: dict[str, str]


class Summary(Contract):
    modules: int
    total_hours: Number
    first_start: date | None
    final_checkpoint: date | None


class HumanOptions(Contract):
    weekly_hours_needed_to_meet_deadline: Number | None
    deferrable_supplementary_modules: list[str]
    note: str


class TimelineState(Contract):
    status: TimelineStatus
    deadline: date | None = None
    options_for_human: HumanOptions | None = None


class Approval(Contract):
    by_role: str
    by: str
    decision: Literal["approve", "reject"]
    comment: str


class Plan(Contract):
    plan_id: str
    version: int
    parent_version: int | None
    employee_key: str
    record_id: str
    track: Track
    track_label: str
    target: str | None
    created_at: datetime
    trigger: str
    status: PlanStatus
    approval_required_from: str
    plan_start: date
    deadline: date | None = None
    capacity: Capacity
    gap_summary: GapSummary
    items: list[PlanItem]
    references: list[Reference]
    versions: Versions
    lineage: Lineage | None
    summary: Summary
    timeline_status: TimelineState
    approval: Approval | None = None
    is_active: bool | None = None


# ------------------------------------------------------------------ schedule events
class ScheduleEvent(Contract):
    """A work-schedule change. Capacity events need a window + hours; deadline events need a new deadline."""

    event_id: str
    employee_id: str
    type: EventType
    start: date | None = None
    end: date | None = None
    hours_per_week: Number | None = Field(default=None, ge=0, le=40)
    new_deadline: date | None = None
    source: str = "event"
    note: str = ""

    @model_validator(mode="after")
    def _shape(self) -> "ScheduleEvent":
        if self.type in CAPACITY_EVENTS:
            if self.start is None or self.end is None or self.hours_per_week is None:
                raise ValueError(f"{self.type} needs start, end and hours_per_week")
            if self.end < self.start:
                raise ValueError("event end before start")
        elif self.type in DEADLINE_EVENTS and self.new_deadline is None:
            raise ValueError(f"{self.type} needs new_deadline")
        return self


class DiffRow(Contract):
    module_id: str
    title: str
    start: tuple[date, date]
    end: tuple[date, date]
    checkpoint: tuple[date, date]
    shift_days: int
    changed: bool


class Diff(Contract):
    plan_id: str
    from_version: int
    to_version: int
    trigger: str
    module_order_unchanged: bool
    final_checkpoint: tuple[date | None, date | None]
    plan_slip_days: int
    timeline_status: tuple[TimelineStatus, TimelineStatus]
    modules: list[DiffRow]
    latency_ms: float | None = None
    event: ScheduleEvent | None = None


# ------------------------------------------------------------------ evaluation results (training feedback loop)
class EvaluationResult(Contract):
    plan_id: str
    version: int
    module_id: str
    rubric_id: str
    rubric_version: str
    scores: dict[str, float]
    weighted_score: float
    pass_threshold: int
    passed: bool
    reviewer_role: str
    reviewer_id: str
    comment: str = ""
    skills_demonstrated: dict[str, int]          # module levels the learner demonstrated (empty if not passed)
    next_step: str                               # pass -> sign-off; fail -> remediation proposal (never a verdict)


class SkillLift(Contract):
    employee_key: str
    plan_id: str
    modules_total: int
    modules_evaluated: int
    modules_passed: int
    lift_points: int                             # sum over skills of (demonstrated level - baseline level)
    per_skill: dict[str, dict[str, int]]         # skill -> {"baseline": b, "after": a}
    results: list[EvaluationResult]


# ------------------------------------------------------------------ API read models
class EmployeeSummary(Contract):
    employee_id: str
    employee_key: str
    track: Track
    target: str | None
    active_version: int | None
    status: PlanStatus | None
    timeline_status: TimelineStatus | None
    final_checkpoint: date | None


class PassedRecord(Contract):
    record_id: str
    employee_key: str
    track: Track
    status: Literal["PASS"]
    issues: list[Issue]
    lineage: Lineage | None


class QuarantinedRecord(Contract):
    record_id: str
    status: Literal["QUARANTINED"]
    routed_to: str
    issues: list[Issue]
    record_masked: dict[str, Any]
    lineage: Lineage


class QualityReport(Contract):
    passed: list[PassedRecord]
    quarantined: list[QuarantinedRecord]
    catalogue_issues: list[Issue]


class GuardReport(Contract):
    as_of: date
    dropped_future_evidence: int
    dropped_future_appraisals: int
    blocked_fields: list[str]


class Insights(Contract):
    employee_key: str
    track: Track
    feature_version: str
    skew_mismatches: list[str]
    unstructured: Unstructured
    quality_flags: list[Issue]
    features: dict[str, Any]
    guard_report: GuardReport


class StageResult(Contract):
    stage: str
    status: Literal["SUCCESS", "FAILED"]
    duration_ms: float | None = None
    result: Any = None
    error: str | None = None
    traceback: str | None = None


class DriftTrigger(Contract):
    type: str
    detail: Any
    action: str


class Drift(Contract):
    snapshot: dict[str, Any]
    triggers: list[DriftTrigger]


class Manifest(Contract):
    run_id: str
    orchestrator: str
    status: Literal["RUNNING", "SUCCESS", "FAILED"]
    started_at: datetime
    finished_at: datetime | None = None
    git_commit: str | None
    versions: dict[str, str]
    inputs_sha256: dict[str, str]
    stages: list[StageResult]
    drift: Drift | None = None


class Option(Contract):
    value: str
    label: str


class EventTypeOption(Option):
    kind: Literal["capacity", "deadline"]


class Meta(Contract):
    tracks: list[Option]
    event_types: list[EventTypeOption]
    skills: dict[str, str]
    severities: list[Severity]
    roles: list[str]
    showcase_employee_ids: list[str]
    versions: dict[str, str]


class SearchHit(Contract):
    doc_id: str
    score: float
    metadata: dict[str, str | None]


class ApprovalResult(Contract):
    plan_id: str
    version: int
    decision: Literal["approve", "reject"]
