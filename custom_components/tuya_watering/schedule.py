"""Schedule calculations with no Home Assistant imports."""

import math
from datetime import datetime, timedelta


def next_run_at(anchor: datetime, interval_hours: int) -> datetime:
    """Return the instant one interval after the anchor."""
    return anchor + timedelta(hours=interval_hours)


def is_due(anchor: datetime, interval_hours: int, now: datetime) -> bool:
    """Return whether a run is due at now."""
    return now >= next_run_at(anchor, interval_hours)


def remaining_seconds(ends_at: datetime | None, now: datetime) -> int | None:
    """Seconds left in a run, rounded up so the last partial second still shows."""
    if ends_at is None:
        return None
    left = (ends_at - now).total_seconds()
    if left <= 0:
        return 0
    return math.ceil(left)


def settle_elapsed(last_run: datetime | None, now: datetime, settle_minutes: int) -> bool:
    """Return whether the post-run settle window has finished.

    A missing last run, or a settle time of zero, does not block the lower limit.
    """
    if last_run is None or settle_minutes <= 0:
        return True
    return now >= last_run + timedelta(minutes=settle_minutes)


def lower_limit_due(
    moisture: float | None, lower: float, *, settle_elapsed: bool
) -> bool:
    """Return whether a fresh reading should start a run from the lower limit."""
    if moisture is None or not settle_elapsed:
        return False
    return moisture <= lower


def scheduled_run_action(moisture: float | None, upper: float | None) -> str:
    """Return what the interval timer should do.

    ``upper`` is None when no moisture sensor is configured. ``moisture`` is
    None when the sensor has no reading published since it last returned.
    """
    if upper is None:
        return "water"
    if moisture is None:
        return "wait"
    if moisture >= upper:
        return "skip"
    return "water"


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
