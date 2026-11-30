"""Domain vocabulary - the single source of truth for tracks, event types, severities and statuses.

The API exposes these through GET /api/meta, so the UI never hard-codes them.
"""

from __future__ import annotations

from enum import StrEnum


class Track(StrEnum):
    ONBOARDING = "onboarding"
    PROMOTION = "promotion"
    POC_SHIFT = "poc_shift"


TRACK_LABELS: dict[str, str] = {
    Track.ONBOARDING: "New-Hire Onboarding",
    Track.PROMOTION: "Internal Promotion",
    Track.POC_SHIFT: "Work-Stack / PoC Shift",
}


class Severity(StrEnum):
    CRITICAL = "CRITICAL"   # record is quarantined
    WARN = "WARN"           # passes with a flag + documented fallback
    FIXED = "FIXED"         # auto-remediated (e.g. PII masked)


class EventType(StrEnum):
    RELEASE_CRUNCH = "release_crunch"
    APPROVED_LEAVE = "approved_leave"
    CLIENT_TRAVEL = "client_travel"
    SHIFT_DUTY = "shift_duty"
    QUARTER_END_CLOSE = "quarter_end_close"
    AUDIT = "audit"
    POC_DEADLINE_SHIFT = "poc_deadline_shift"


CAPACITY_EVENTS: frozenset[str] = frozenset({
    EventType.RELEASE_CRUNCH, EventType.APPROVED_LEAVE, EventType.CLIENT_TRAVEL,
    EventType.SHIFT_DUTY, EventType.QUARTER_END_CLOSE, EventType.AUDIT,
})
DEADLINE_EVENTS: frozenset[str] = frozenset({EventType.POC_DEADLINE_SHIFT})

EVENT_LABELS: dict[str, str] = {
    EventType.RELEASE_CRUNCH: "Release crunch", EventType.APPROVED_LEAVE: "Approved leave",
    EventType.CLIENT_TRAVEL: "Client travel", EventType.SHIFT_DUTY: "Shift duty",
    EventType.QUARTER_END_CLOSE: "Quarter-end close", EventType.AUDIT: "Audit",
    EventType.POC_DEADLINE_SHIFT: "PoC / assignment deadline shift",
}


class PlanStatus(StrEnum):
    PENDING_APPROVAL = "PENDING_APPROVAL"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class TimelineStatus(StrEnum):
    ON_TRACK = "ON_TRACK"
    AT_RISK = "AT_RISK"


class Priority(StrEnum):
    CORE = "core"
    SUPPLEMENTARY = "supplementary"
