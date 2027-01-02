"""A preferred read can change arrival time, never approval or financial policy."""
from datetime import datetime, timedelta, timezone
from unittest import TestCase

from .freshness import next_read, with_export_time

NOON = datetime(2028, 2, 28, 12, tzinfo=timezone.utc)
HOUR = timedelta(hours=1)
POLICY = dict(interval=1440, start="2028-02-28", end="2028-03-02", export_time="06:00")


class ExportTime(TestCase):
    def test_keep_regular_read_across_midnight_and_leap_day(self):
        policy = with_export_time(POLICY, NOON.astimezone(timezone(-8*HOUR)), {})
        self.assertEqual(policy["regular_read"], "12:00")
        early = NOON + 18*HOUR
        self.assertEqual(next_read(policy, NOON, ""), early)
        for through in ("", POLICY["start"]):
            self.assertEqual(next_read(policy, early, through), NOON + 24*HOUR)
        self.assertEqual(next_read(policy, NOON+24*HOUR, POLICY["start"]), early+24*HOUR)
        revised = with_export_time(POLICY | dict(regular_read="17:00"), early, policy)
        self.assertEqual(revised, policy)
        self.assertEqual(next_read(policy, NOON+96*HOUR, policy["end"]), NOON+120*HOUR)
        self.assertEqual(next_read(policy, NOON+240*HOUR, ""), NOON+264*HOUR)

    def test_never_extra_read_when_current_or_before_first_complete_day(self):
        policy = with_export_time(POLICY | dict(export_time="16:00"), NOON, {})
        self.assertEqual(next_read(policy, NOON, ""), NOON+24*HOUR)
        self.assertEqual(next_read(policy, NOON+24*HOUR, ""), NOON+28*HOUR)
        self.assertEqual(next_read(policy, NOON+24*HOUR, POLICY["start"]), NOON+48*HOUR)

    def test_bad_combinations_and_disable(self):
        for overrides in (dict(interval=60), dict(synthetic=True), dict(catch_up=True),
                          dict(export_time="24:00"), dict(export_time="08:60"), dict(export_time=True)):
            with self.assertRaises(ValueError):
                with_export_time(POLICY | overrides, NOON, {})
        disabled = with_export_time(POLICY | dict(export_time=""), NOON, POLICY)
        self.assertNotIn("regular_read", disabled)
        self.assertEqual(next_read(disabled, NOON, ""), NOON+24*HOUR)
