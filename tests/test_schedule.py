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


if __name__ == "__main__":
    unittest.main()
