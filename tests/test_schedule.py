"""Schedule math. Loaded from the file so the integration package is not imported."""

import importlib.util
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

UTC = timezone.utc


def _schedule():
    path = (
        Path(__file__).resolve().parents[1]
        / "custom_components"
        / "tuya_watering"
        / "schedule.py"
    )
    spec = importlib.util.spec_from_file_location("tuya_watering_schedule", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class ScheduleTest(unittest.TestCase):
    def setUp(self):
        self.schedule = _schedule()

    def test_next_run_adds_the_interval(self):
        anchor = datetime(2026, 12, 7, 12, 0, tzinfo=UTC)
        self.assertEqual(
            self.schedule.next_run_at(anchor, 72), anchor + timedelta(hours=72)
        )

    def test_a_run_is_not_due_before_the_interval(self):
        anchor = datetime(2026, 12, 7, 12, 0, tzinfo=UTC)
        self.assertFalse(
            self.schedule.is_due(anchor, 72, anchor + timedelta(hours=71, minutes=59))
        )

    def test_a_run_is_due_at_the_interval(self):
        anchor = datetime(2026, 12, 7, 12, 0, tzinfo=UTC)
        self.assertTrue(self.schedule.is_due(anchor, 72, anchor + timedelta(hours=72)))

    def test_manual_run_restarts_a_full_interval_when_enabled(self):
        anchor = datetime(2026, 12, 7, 0, 0, tzinfo=UTC)
        manual_at = anchor + timedelta(hours=8)
        self.assertEqual(
            self.schedule.anchor_after_run(
                anchor, manual_at, manual=True, reset_on_manual=True
            ),
            manual_at,
        )
        self.assertEqual(
            self.schedule.next_run_at(manual_at, 12), manual_at + timedelta(hours=12)
        )

    def test_manual_run_keeps_the_existing_schedule_when_disabled(self):
        anchor = datetime(2026, 12, 7, 0, 0, tzinfo=UTC)
        manual_at = anchor + timedelta(hours=8)
        self.assertEqual(
            self.schedule.anchor_after_run(
                anchor, manual_at, manual=False, reset_on_manual=False
            ),
            manual_at,
        )
        kept = self.schedule.anchor_after_run(
            anchor, manual_at, manual=True, reset_on_manual=False
        )
        self.assertEqual(kept, anchor)
        self.assertEqual(self.schedule.next_run_at(kept, 12), anchor + timedelta(hours=12))


class MoistureTest(unittest.TestCase):
    def setUp(self):
        self.schedule = _schedule()

    def test_settle_time_blocks_then_allows_the_lower_limit(self):
        last = datetime(2026, 12, 18, 8, 0, tzinfo=UTC)
        during = last + timedelta(minutes=30)
        after = last + timedelta(minutes=60)
        self.assertFalse(self.schedule.settle_elapsed(last, during, 60))
        self.assertTrue(self.schedule.settle_elapsed(last, after, 60))
        self.assertFalse(
            self.schedule.lower_limit_due(39, 40, settle_elapsed=False)
        )
        self.assertTrue(self.schedule.lower_limit_due(40, 40, settle_elapsed=True))
        self.assertFalse(self.schedule.lower_limit_due(41, 40, settle_elapsed=True))

    def test_zero_settle_time_does_not_block(self):
        last = datetime(2026, 12, 18, 8, 0, tzinfo=UTC)
        self.assertTrue(
            self.schedule.settle_elapsed(last, last + timedelta(seconds=1), 0)
        )

    def test_timer_uses_the_upper_limit_and_waits_without_a_fresh_reading(self):
        self.assertEqual(self.schedule.scheduled_run_action(None, None), "water")
        self.assertEqual(self.schedule.scheduled_run_action(None, 80), "wait")
        self.assertEqual(self.schedule.scheduled_run_action(79, 80), "water")
        self.assertEqual(self.schedule.scheduled_run_action(80, 80), "skip")

    def test_a_missing_reading_does_not_trip_the_lower_limit(self):
        self.assertFalse(self.schedule.lower_limit_due(None, 40, settle_elapsed=True))

    def test_an_unchanged_dry_reading_can_trip_the_lower_limit_after_settle(self):
        self.assertTrue(self.schedule.lower_limit_due(42, 42, settle_elapsed=True))
        self.assertFalse(self.schedule.lower_limit_due(42, 42, settle_elapsed=False))

    def test_remaining_seconds_rounds_up_until_the_run_ends(self):
        ends = datetime(2026, 12, 18, 8, 0, 25, tzinfo=UTC)
        self.assertEqual(
            self.schedule.remaining_seconds(ends, datetime(2026, 12, 18, 8, 0, 0, tzinfo=UTC)),
            25,
        )
        self.assertEqual(
            self.schedule.remaining_seconds(
                ends, datetime(2026, 12, 18, 8, 0, 0, 200000, tzinfo=UTC)
            ),
            25,
        )
        self.assertEqual(
            self.schedule.remaining_seconds(ends, datetime(2026, 12, 18, 8, 0, 24, tzinfo=UTC)),
            1,
        )
        self.assertEqual(self.schedule.remaining_seconds(ends, ends), 0)
        self.assertIsNone(self.schedule.remaining_seconds(None, ends))


if __name__ == "__main__":
    unittest.main()
