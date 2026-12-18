"""Schedule and device writes for one watering controller."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Callable, Literal

from homeassistant.const import ATTR_ENTITY_ID, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import (
    async_call_later,
    async_track_point_in_utc_time,
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    CONF_DURATION,
    CONF_ENTITY_ID,
    CONF_INTERVAL,
    CONF_LOWER_LIMIT,
    CONF_MOISTURE_ENTITY,
    CONF_RESET_ON_MANUAL,
    CONF_SETTLE_MINUTES,
    CONF_UPPER_LIMIT,
    DEFAULT_DURATION,
    DEFAULT_INTERVAL,
    DEFAULT_LOWER_LIMIT,
    DEFAULT_RESET_ON_MANUAL,
    DEFAULT_SETTLE_MINUTES,
    DEFAULT_UPPER_LIMIT,
    DOMAIN,
    MAX_DURATION,
    MIN_DURATION,
    RETRY_SECONDS,
    RUN_MARGIN_SECONDS,
    STARTUP_GRACE_SECONDS,
    STORAGE_VERSION,
)
from .schedule import (
    anchor_after_run,
    is_due,
    lower_limit_due,
    next_run_at,
    scheduled_run_action,
    remaining_seconds,
    settle_elapsed,
)

_LOGGER = logging.getLogger(__name__)

Listener = Callable[[], None]
RunResult = Literal["started", "busy", "unavailable", "failed"]
RunSource = Literal["manual", "schedule", "lower_limit"]


class WateringController:
    """Own the watering schedule for a single LocalTuya run-duration entity."""

    def __init__(self, hass: HomeAssistant, entry) -> None:
        """Initialize a controller for one config entry."""
        self.hass = hass
        self.entry = entry
        self.schedule_anchor: datetime | None = None
        self._last_run: datetime | None = None
        self.running = False
        self._run_ends_at: datetime | None = None
        self._tick_unsub: Callable[[], None] | None = None
        self._duration_unsub: Callable[[], None] | None = None
        self._store: Store = Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}")
        self._listeners: list[Listener] = []
        self._schedule_unsub: Callable[[], None] | None = None
        self._busy_unsub: Callable[[], None] | None = None
        self._unloaded = False
        self._lock = asyncio.Lock()
        self._moisture_unsub: Callable[[], None] | None = None
        self._lower_retry_unsub: Callable[[], None] | None = None
        self._settle_unsub: Callable[[], None] | None = None
        self._moisture_value: float | None = None
        self._moisture_fresh = False
        self._started_at = dt_util.utcnow()
        self._limits_warned = False

    @property
    def entity_id(self) -> str:
        """LocalTuya number entity that starts watering when written."""
        return self.entry.options.get(CONF_ENTITY_ID, self.entry.data[CONF_ENTITY_ID])

    @property
    def duration(self) -> int:
        """Configured run length in seconds."""
        return int(self.entry.options.get(CONF_DURATION, DEFAULT_DURATION))

    @property
    def interval_hours(self) -> int:
        """Configured hours between runs."""
        return int(self.entry.options.get(CONF_INTERVAL, DEFAULT_INTERVAL))

    @property
    def moisture_entity_id(self) -> str | None:
        """Optional moisture sensor. Empty means the interval waters on its own."""
        value = self.entry.options.get(CONF_MOISTURE_ENTITY) or ""
        return value or None

    @property
    def lower_limit(self) -> float:
        """Moisture at or below this starts a run before the interval."""
        return float(self.entry.options.get(CONF_LOWER_LIMIT, DEFAULT_LOWER_LIMIT))

    @property
    def upper_limit(self) -> float:
        """The interval waters only when a fresh reading is below this."""
        return float(self.entry.options.get(CONF_UPPER_LIMIT, DEFAULT_UPPER_LIMIT))

    @property
    def settle_minutes(self) -> int:
        """Minutes after a run during which the lower limit cannot start another."""
        return int(self.entry.options.get(CONF_SETTLE_MINUTES, DEFAULT_SETTLE_MINUTES))

    def _moisture_active(self) -> bool:
        """Return whether moisture limits can decide a run."""
        if self.moisture_entity_id is None:
            return False
        if self.lower_limit < self.upper_limit:
            return True
        if not self._limits_warned:
            self._limits_warned = True
            _LOGGER.error(
                "Lower moisture limit %s is not below upper limit %s. "
                "Moisture triggers are off and the interval waters on its own",
                self.lower_limit,
                self.upper_limit,
            )
        return False

    @property
    def reset_on_manual(self) -> bool:
        """Whether a manual run moves the next automatic run by a full interval."""
        return bool(self.entry.options.get(CONF_RESET_ON_MANUAL, DEFAULT_RESET_ON_MANUAL))

    @property
    def last_run(self) -> datetime | None:
        """Time of the last successful watering request."""
        return self._last_run

    @property
    def watering(self) -> bool:
        """Return whether the configured watering duration is still in progress."""
        if self._run_ends_at is None:
            return False
        return dt_util.utcnow() < self._run_ends_at

    @property
    def watering_remaining(self) -> int | None:
        """Seconds left in the current run, or None when the duration has ended."""
        if self._run_ends_at is None:
            return None
        left = remaining_seconds(self._run_ends_at, dt_util.utcnow())
        if left is None or left <= 0:
            return None
        return left

    @property
    def next_run(self) -> datetime | None:
        """Time of the next scheduled request."""
        if self.schedule_anchor is None:
            return None
        return next_run_at(self.schedule_anchor, self.interval_hours)

    def add_listener(self, listener: Listener) -> Callable[[], None]:
        """Subscribe to schedule changes. Returns an unsubscribe callback."""
        self._listeners.append(listener)

        def _remove() -> None:
            if listener in self._listeners:
                self._listeners.remove(listener)

        return _remove

    async def async_setup(self) -> None:
        """Load the last anchor and arm the next run."""
        stored = await self._store.async_load() or {}
        self.schedule_anchor = _parse_stored_time(stored.get("schedule_anchor"))
        self._last_run = _parse_stored_time(stored.get("last_run"))
        if self.schedule_anchor is None:
            legacy_anchor = _parse_stored_time(stored.get("anchor"))
            self.schedule_anchor = legacy_anchor
            if legacy_anchor is not None and stored.get("has_run"):
                self._last_run = legacy_anchor
        if self.schedule_anchor is None:
            self.schedule_anchor = dt_util.utcnow()
            self._last_run = None
            await self._async_save()
        self._listen_moisture()
        self._arm_settle_check()
        self._arm_next()

    async def async_shutdown(self) -> None:
        """Cancel timers. A write already in flight may still finish."""
        self._unloaded = True
        self._cancel_schedule()
        if self._moisture_unsub is not None:
            self._moisture_unsub()
            self._moisture_unsub = None
        self._cancel_lower_retry()
        self._cancel_settle_check()
        self._cancel_run_timers()
        self._run_ends_at = None
        self.running = False

    async def async_water_now(self) -> None:
        """Start one run from the button or service.

        A press during an estimated run is ignored. That replaces the script
        blueprint lockout.
        """
        result = await self.async_run(source="manual")
        if result in ("busy", "started"):
            return
        if result == "unavailable":
            raise HomeAssistantError(
                f"{self.entity_id} is unavailable. Watering was not started."
            )
        raise HomeAssistantError("Watering was not started.")

    async def async_run(self, *, source: RunSource) -> RunResult:
        """Write the configured duration once."""
        scheduled = source == "schedule"
        async with self._lock:
            if self._unloaded:
                return "unavailable"
            if self.running:
                _LOGGER.info(
                    "Ignored a watering request because a run is already in progress"
                )
                return "busy"
            duration = self.duration
            if duration < MIN_DURATION or duration > MAX_DURATION:
                _LOGGER.error(
                    "Run duration %s is outside %s-%s seconds. No request was sent",
                    duration,
                    MIN_DURATION,
                    MAX_DURATION,
                )
                if scheduled and not self._unloaded:
                    self._arm_retry()
                return "failed"
            if not self._source_available():
                if scheduled:
                    _LOGGER.warning(
                        "%s is unavailable. Retrying the due watering in %s seconds",
                        self.entity_id,
                        RETRY_SECONDS,
                    )
                    self._arm_retry()
                else:
                    _LOGGER.error(
                        "Watering was not started because %s is unavailable",
                        self.entity_id,
                    )
                return "unavailable"
            self.running = True
            self._run_ends_at = dt_util.utcnow() + timedelta(seconds=duration)
            self._cancel_schedule()
            self._arm_countdown()
            self._duration_unsub = async_call_later(
                self.hass, duration, self._async_finish_duration
            )
            self._busy_unsub = async_call_later(
                self.hass, duration + RUN_MARGIN_SECONDS, self._async_clear_running
            )

        self._notify()
        try:
            await self.hass.services.async_call(
                "number",
                "set_value",
                {ATTR_ENTITY_ID: self.entity_id, "value": duration},
                blocking=True,
            )
        except HomeAssistantError:
            _LOGGER.exception("Writing run duration to %s failed", self.entity_id)
            self.running = False
            self._run_ends_at = None
            self._cancel_run_timers()
            self._notify()
            if not self._unloaded:
                if scheduled:
                    self._arm_retry()
                else:
                    self._arm_next()
            return "failed"

        self._cancel_lower_retry()
        now = dt_util.utcnow()
        self._last_run = now
        if self.schedule_anchor is not None and source != "lower_limit":
            self.schedule_anchor = anchor_after_run(
                self.schedule_anchor,
                now,
                manual=source == "manual",
                reset_on_manual=self.reset_on_manual,
            )
        await self._async_save()
        if not self._unloaded:
            self._arm_next()
            self._arm_settle_check()
        else:
            self.running = False
            self._run_ends_at = None
            self._cancel_run_timers()
        self._notify()
        _LOGGER.info(
            "Started watering for %s seconds via %s. Next run at %s",
            duration,
            self.entity_id,
            self.next_run,
        )
        return "started"

    @callback
    def _source_available(self) -> bool:
        state = self.hass.states.get(self.entity_id)
        return state is not None and state.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN)

    def _arm_next(self) -> None:
        self._cancel_schedule()
        if self.schedule_anchor is None or self._unloaded:
            return
        now = dt_util.utcnow()
        if is_due(self.schedule_anchor, self.interval_hours, now):
            if self._moisture_active():
                _LOGGER.info(
                    "Interval elapsed. The next check uses a moisture reading published after startup"
                )
            else:
                _LOGGER.info(
                    "Watering is due. Waiting %s seconds for the device, then starting one run",
                    STARTUP_GRACE_SECONDS,
                )
            self._schedule_unsub = async_call_later(
                self.hass, STARTUP_GRACE_SECONDS, self._async_on_schedule
            )
            return
        nxt = next_run_at(self.schedule_anchor, self.interval_hours)
        _LOGGER.debug("Next watering at %s", nxt)
        self._schedule_unsub = async_track_point_in_utc_time(
            self.hass, self._async_on_schedule, nxt
        )

    def _arm_retry(self) -> None:
        self._cancel_schedule()
        if self._unloaded:
            return
        self._schedule_unsub = async_call_later(
            self.hass, RETRY_SECONDS, self._async_on_schedule
        )

    def _cancel_schedule(self) -> None:
        if self._schedule_unsub is not None:
            self._schedule_unsub()
            self._schedule_unsub = None

    async def _async_on_schedule(self, _now: datetime) -> None:
        self._schedule_unsub = None
        await self._async_scheduled_check()

    async def _async_scheduled_check(self) -> None:
        """Apply the upper limit when the interval elapses."""
        upper = self.upper_limit if self._moisture_active() else None
        moisture = self._live_moisture()
        action = scheduled_run_action(moisture, upper)
        if action == "wait":
            _LOGGER.info(
                "Interval elapsed and %s has no reading since it returned. Waiting",
                self.moisture_entity_id,
            )
            self._arm_retry()
            return
        if action == "skip":
            self.schedule_anchor = dt_util.utcnow()
            await self._async_save()
            self._arm_next()
            self._notify()
            _LOGGER.info(
                "Skipped the scheduled run because moisture is %s, at or above %s",
                moisture,
                upper,
            )
            return
        await self.async_run(source="schedule")

    def _listen_moisture(self) -> None:
        if self.moisture_entity_id is None:
            return
        self._moisture_unsub = async_track_state_change_event(
            self.hass,
            [self.moisture_entity_id],
            self._async_moisture_event,
        )

    async def _async_moisture_event(self, event) -> None:
        """Handle one published moisture value. Restored state does not arrive here."""
        if self._unloaded:
            return
        new_state = event.data.get("new_state")
        if new_state is None or new_state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            self._moisture_fresh = False
            self._moisture_value = None
            self._notify()
            return
        try:
            moisture = float(new_state.state)
        except (TypeError, ValueError):
            self._moisture_fresh = False
            self._moisture_value = None
            self._notify()
            return
        self._moisture_fresh = True
        self._moisture_value = moisture
        self._notify()
        if (
            self.schedule_anchor is not None
            and is_due(self.schedule_anchor, self.interval_hours, dt_util.utcnow())
        ):
            await self._async_scheduled_check()
            return
        if not settle_elapsed(self._last_run, dt_util.utcnow(), self.settle_minutes):
            _LOGGER.debug(
                "Moisture is %s during the settle time. It will be checked when the settle time ends",
                moisture,
            )
            return
        await self._async_consider_lower_limit()

    async def _async_consider_lower_limit(self) -> None:
        """Start a run from the lower limit, and retry if the pump cannot be written."""
        if not self._moisture_active():
            return
        if (
            self.schedule_anchor is not None
            and is_due(self.schedule_anchor, self.interval_hours, dt_util.utcnow())
        ):
            await self._async_scheduled_check()
            return
        now = dt_util.utcnow()
        if not lower_limit_due(
            self._live_moisture(),
            self.lower_limit,
            settle_elapsed=settle_elapsed(self._last_run, now, self.settle_minutes),
        ):
            return
        result = await self.async_run(source="lower_limit")
        if result in ("unavailable", "failed"):
            self._arm_lower_retry()

    def _live_moisture(self) -> float | None:
        """Return a reading published after this controller started.

        The state restored at startup is ignored. A later write of that same
        number counts, so the interval can proceed when the sensor is quiet.
        """
        if not self._moisture_active():
            return None
        if self._moisture_fresh:
            return self._moisture_value
        state = self.hass.states.get(self.moisture_entity_id)
        if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            return None
        updated = state.last_updated
        if updated is None or updated < self._started_at:
            return None
        try:
            moisture = float(state.state)
        except (TypeError, ValueError):
            return None
        self._moisture_fresh = True
        self._moisture_value = moisture
        return moisture

    def _arm_settle_check(self) -> None:
        """When the settle time ends, check whether the current reading is still dry."""
        self._cancel_settle_check()
        if (
            self._unloaded
            or not self._moisture_active()
            or self._last_run is None
            or self.settle_minutes <= 0
        ):
            return
        remaining = (
            self._last_run + timedelta(minutes=self.settle_minutes) - dt_util.utcnow()
        ).total_seconds()
        if remaining <= 0:
            return
        self._settle_unsub = async_call_later(
            self.hass, remaining, self._async_settle_elapsed
        )

    def _cancel_settle_check(self) -> None:
        if self._settle_unsub is not None:
            self._settle_unsub()
            self._settle_unsub = None

    async def _async_settle_elapsed(self, _now: datetime) -> None:
        self._settle_unsub = None
        await self._async_consider_lower_limit()

    def _arm_lower_retry(self) -> None:
        self._cancel_lower_retry()
        if self._unloaded:
            return
        self._lower_retry_unsub = async_call_later(
            self.hass, RETRY_SECONDS, self._async_lower_retry
        )

    def _cancel_lower_retry(self) -> None:
        if self._lower_retry_unsub is not None:
            self._lower_retry_unsub()
            self._lower_retry_unsub = None

    async def _async_lower_retry(self, _now: datetime) -> None:
        self._lower_retry_unsub = None
        await self._async_consider_lower_limit()

    def _arm_countdown(self) -> None:
        """Publish the remaining seconds once a second while a run is in progress."""
        self._cancel_countdown()
        if self._unloaded:
            return
        self._tick_unsub = async_track_time_interval(
            self.hass, self._async_countdown_tick, timedelta(seconds=1)
        )

    def _cancel_countdown(self) -> None:
        if self._tick_unsub is not None:
            self._tick_unsub()
            self._tick_unsub = None

    @callback
    def _async_countdown_tick(self, _now: datetime) -> None:
        if self.watering_remaining is None:
            self._cancel_countdown()
            return
        self._notify()

    async def _async_finish_duration(self, _now: datetime) -> None:
        """Clear the countdown when the configured duration ends."""
        self._duration_unsub = None
        if self._run_ends_at is not None and dt_util.utcnow() < self._run_ends_at:
            remaining = (self._run_ends_at - dt_util.utcnow()).total_seconds()
            self._duration_unsub = async_call_later(
                self.hass, max(remaining, 0.05), self._async_finish_duration
            )
            return
        self._cancel_countdown()
        self._notify()

    async def _async_clear_running(self, _now: datetime) -> None:
        self._busy_unsub = None
        self.running = False
        self._run_ends_at = None
        self._cancel_run_timers()
        self._notify()

    def _cancel_run_timers(self) -> None:
        if self._busy_unsub is not None:
            self._busy_unsub()
            self._busy_unsub = None
        if self._duration_unsub is not None:
            self._duration_unsub()
            self._duration_unsub = None
        self._cancel_countdown()

    async def _async_save(self) -> None:
        await self._store.async_save(
            {
                "schedule_anchor": (
                    self.schedule_anchor.isoformat() if self.schedule_anchor else None
                ),
                "last_run": self._last_run.isoformat() if self._last_run else None,
            }
        )

    def _notify(self) -> None:
        for listener in list(self._listeners):
            listener()


def _parse_stored_time(value: object) -> datetime | None:
    if not isinstance(value, str):
        return None
    return dt_util.parse_datetime(value)
