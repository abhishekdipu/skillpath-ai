from datetime import date

from skillpath.pipeline.s5_planning.scheduler import (daily_minutes, hours_needed_for_deadline, next_monday_after,
                                                      schedule, validate_prerequisites)

MODS = [{"module_id": "A", "hours": 6, "prerequisites": []}, {"module_id": "B", "hours": 6, "prerequisites": ["A"]}]


def test_next_monday_after():
    assert next_monday_after(date(2026, 11, 30)) == date(2026, 12, 7)   # Monday -> next Monday
    assert next_monday_after(date(2026, 12, 2)) == date(2026, 12, 7)


def test_capacity_is_zero_on_weekends_and_overridden_by_windows():
    leave = [{"start": "2026-12-08", "end": "2026-12-08", "hours_per_week": 0}]
    assert daily_minutes(date(2026, 12, 12), 6, []) == 0             # Saturday
    assert daily_minutes(date(2026, 12, 7), 6, []) == 72             # 6 h/week = 72 min/day
    assert daily_minutes(date(2026, 12, 8), 6, leave) == 0


def test_sequential_schedule_and_checkpoints():
    items = schedule([dict(m) for m in MODS], date(2026, 12, 7), 6, [])
    assert items[0]["start_date"] == "2026-12-07" and items[0]["end_date"] == "2026-12-11"   # 6 h at 72 min/day
    assert items[1]["start_date"] > items[0]["end_date"]
    assert items[0]["checkpoint_date"] == "2026-12-15"                                       # +2 working days
    assert validate_prerequisites(items, MODS) == []


def test_reduced_capacity_pushes_dates_later():
    base = schedule([dict(m) for m in MODS], date(2026, 12, 7), 6, [])
    crunch = schedule([dict(m) for m in MODS], date(2026, 12, 7), 6,
                      [{"start": "2026-12-07", "end": "2026-12-18", "hours_per_week": 1.5}])
    assert crunch[-1]["end_date"] > base[-1]["end_date"]


def test_prerequisite_violation_is_detected():
    bad = [{"module_id": "A", "start_date": "2026-12-07", "end_date": "2026-12-11"},
           {"module_id": "B", "start_date": "2026-12-10", "end_date": "2026-12-15"}]
    assert validate_prerequisites(bad, MODS)


def test_hours_needed_for_deadline():
    ordered = [dict(m) for m in MODS]
    assert hours_needed_for_deadline(ordered, date(2026, 12, 7), [], date(2026, 12, 31), 6) == 6
    assert hours_needed_for_deadline(ordered, date(2026, 12, 7), [], date(2026, 12, 8), 6, cap=10) is None
