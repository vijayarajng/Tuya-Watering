"""Schedule calculations with no Home Assistant imports."""

from datetime import datetime, timedelta


def next_run_at(anchor: datetime, interval_hours: int) -> datetime:
    """Return the instant one interval after the anchor."""
    return anchor + timedelta(hours=interval_hours)


def is_due(anchor: datetime, interval_hours: int, now: datetime) -> bool:
    """Return whether a run is due at now."""
    return now >= next_run_at(anchor, interval_hours)


def settle_elapsed(last_run: datetime | None, now: datetime, settle_minutes: int) -> bool:
    """Return whether the post-run settle window has finished.

    A missing last run, or a settle time of zero, does not block the lower limit.
    """
    if last_run is None or settle_minutes <= 0:
        return True
    return now >= last_run + timedelta(minutes=settle_minutes)


def reading_changed(old_state: str | None, new_state: str) -> bool:
    """Return whether this publish is a new moisture number.

    Attribute refreshes repeat the same state and must not start another run.
    A report after the sensor was unavailable is a new reading.
    """
    if old_state is None or old_state in ("unavailable", "unknown"):
        return True
    return old_state != new_state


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
