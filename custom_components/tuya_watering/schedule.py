"""Schedule calculations with no Home Assistant imports."""

from datetime import datetime, timedelta


def next_run_at(anchor: datetime, interval_hours: int) -> datetime:
    """Return the instant one interval after the anchor."""
    return anchor + timedelta(hours=interval_hours)


def is_due(anchor: datetime, interval_hours: int, now: datetime) -> bool:
    """Return whether a run is due at now."""
    return now >= next_run_at(anchor, interval_hours)


def anchor_after_run(
    schedule_anchor: datetime,
    now: datetime,
    *,
    manual: bool,
    reset_on_manual: bool,
) -> datetime:
    """Return the anchor that determines the next automatic run.

    A manual run keeps the current anchor unless reset_on_manual is set.
    An automatic run always starts the interval from now.
    """
    if manual and not reset_on_manual:
        return schedule_anchor
    return now
