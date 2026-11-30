"""Request bodies for the HTTP API. Responses (and the schedule-event body) are domain contracts."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class RunRequest(BaseModel):
    fresh: bool = False        # non-destructive by default; True wipes runtime state (history, approvals, events)
    with_events: bool = False  # replay the sample schedule-change events after the batch


class ApprovalRequest(BaseModel):
    """The deciding role is the caller's X-Role; it must be the plan's approval_required_from."""
    version: int
    decision: Literal["approve", "reject"]
    approver: str
    comment: str = ""
