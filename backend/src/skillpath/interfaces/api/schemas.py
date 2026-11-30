"""Request bodies for the HTTP API (response bodies are the domain models)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from skillpath.domain.enums import EventType


class RunRequest(BaseModel):
    with_events: bool = False
    fresh: bool = True


class EventRequest(BaseModel):
    event_id: str
    employee_id: str
    type: EventType
    start: str | None = None
    end: str | None = None
    hours_per_week: float | None = None
    new_deadline: str | None = None
    source: str = "ui"
    note: str = ""


class ApprovalRequest(BaseModel):
    version: int
    decision: Literal["approve", "reject"]
    role: str = "reporting_manager"
    approver: str
    comment: str = ""
