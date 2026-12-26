"""UTC coverage, downtime and correction semantics using fictional snapshots."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from . import freshness, ingest, ops, watch
from .test_ops import Rehearsal


START = datetime(2028, 2, 28, tzinfo=timezone.utc)
POLICY = dict(scope="Trial", kind="USD", start="2028-02-28", end="2028-03-02",
              limit="300", threshold=95, interval=60, freshness=0, paused=False)
DAY = timedelta(days=1)
HOUR = timedelta(hours=1)


class Coverage(TestCase):
    def test_catch_up_rollover_close_and_normal_cadence(self):
        daily = POLICY | dict(interval=1440, catch_up=True)
        noon = START + DAY + 12*HOUR
        for policy, cutoff, now, expected in (
            (daily, "", noon, noon + HOUR/4),
            (daily, POLICY["start"], noon, START + 2*DAY),
            (daily, POLICY["start"], START + 2*DAY, START + 2*DAY + HOUR/4),
            (daily, POLICY["end"], START + 5*DAY, START + 6*DAY),
            (daily, "", START + 11*DAY, START + 12*DAY),
            (daily | dict(interval=1), "", noon, noon + HOUR/60),
            (POLICY, "", noon, noon + HOUR),
        ):
            self.assertEqual(freshness.next_read(policy, now.astimezone(timezone(-8*HOUR)), cutoff), expected)

    def test_calendar_and_tolerance(self):
        state = dict(policy=POLICY, rows=[["2028-02-28", "30"]])
        for offset, status, lag in ((1, "current", 0), (2, "stale", 1), (40, "stale", 3)):
            result = freshness.describe(state, {}, START + offset * DAY)
            self.assertEqual((result["status"], result["lag"]), (status, lag))
        state["policy"] = POLICY | dict(freshness=3)
        self.assertEqual(freshness.describe(state, {}, START+2*DAY)["status"], "delayed")
        self.assertEqual(freshness.describe(state, {}, START+4*DAY)["status"], "stale")
        self.assertEqual(freshness.describe(state, {}, START)["status"], "clock")
        self.assertFalse(freshness.describe(state, {}, START+DAY)["accepted"])
        state["manual_accepted"] = (START+DAY).isoformat()
        self.assertEqual(freshness.describe(state, {}, START+DAY)["accepted"], state["manual_accepted"])
        with self.assertRaises(ValueError):
            freshness.describe(state, {}, datetime(2028, 3, 1))

    def test_missing_paused_and_complete(self):
        self.assertEqual(freshness.describe({}, {}, START)["status"], "empty")
        state = dict(policy=POLICY, rows=[])
        self.assertEqual(freshness.describe(state, {}, START+DAY)["lag"], 1)
        self.assertEqual(freshness.describe(state, {}, START)["status"], "waiting")
        state["rows"] = [[str((START+i*DAY).date()), "0"] for i in range(4)]
        self.assertEqual(freshness.describe(state, {}, START+30*DAY)["status"], "closed")
        self.assertEqual(freshness.describe(state, {"paused": True}, START+30*DAY)["status"], "paused")


class ScheduledCoverage(Rehearsal):
    def setUp(self):
        super().setUp()
        self.owner_seat = self.owner("Trial")
        self.now = START + DAY
        watch.change(self.owner_seat, 0, "save", POLICY, now=self.now)
        self.path = Path(self.change("connect", complete="yes", automatic="yes", kind="csv")["path"])

    def change(self, action, **data):
        seat = self.owner_seat
        return ingest.change(seat, watch.read(seat)["version"], ingest.read(seat, now=self.now)["version"],
                             action, data, now=self.now)

    def describe(self):
        return freshness.describe(watch.read(self.owner_seat), ingest.read(self.owner_seat, now=self.now), self.now)

    def publish(self, *indices, first=30):
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text("date,scope,unit,amount\n" + "".join(
            f"{(START+i*DAY).date()},Trial,USD,{first if i == 0 else 80}\n" for i in indices))
        tmp.replace(self.path)
        return self.change("refresh")

    def test_reread_does_not_advance_coverage_or_approval(self):
        self.publish(0)
        first = self.describe()
        self.assertTrue(first["current"])
        self.now += DAY
        self.assertEqual(self.describe()["status"], "overdue")
        watch.tick(self.owner_seat, now=self.now)
        self.assertEqual(self.publish(0)["status"], "duplicate")
        reread = self.describe()
        self.assertEqual(reread["status"], "stale")
        self.assertEqual(reread["lag"], 1)
        self.assertEqual(reread["success"], self.now.isoformat())
        self.assertEqual(reread["accepted"], first["accepted"])
        self.assertIsNone(reread["publication"])
        self.publish(0, 1, first=70)
        review = self.describe()
        self.assertEqual((review["status"], review["cutoff"]), ("review", "2028-02-28"))
        self.change("accept", corrected="yes")
        final = self.describe()
        self.assertTrue(final["corrected"])
        self.assertEqual(final["accepted"], self.now.isoformat())
        self.assertEqual(final["cutoff"], "2028-02-29")
        ops.set_pause(True)
        self.assertEqual(self.describe()["status"], "paused")

    def test_daily_catch_up_accepts_late_publication_but_never_a_correction(self):
        seat = self.owner_seat
        self.now += 12*HOUR
        watch.change(seat, watch.read(seat)["version"], "save",
                     POLICY | dict(interval=1440, catch_up=True), now=self.now)
        self.assertTrue(ingest.tick(seat, now=self.now))
        self.assertEqual(self.describe()["status"], "waiting")
        self.path.write_text("date,scope,unit,amount\n2028-02-28,Trial,USD,30\n")
        self.assertFalse(ingest.tick(seat, now=self.now + HOUR/5))
        self.now += HOUR/4
        self.assertTrue(ingest.tick(seat, now=self.now))
        self.assertEqual(ingest.read(seat, now=self.now)["due"], START + 2*DAY)
        self.assertEqual(self.describe()["status"], "current")
        self.now = START + 2*DAY
        version = watch.read(seat)["version"]
        self.assertTrue(ingest.tick(seat, now=self.now))
        self.assertEqual(watch.read(seat)["version"], version)
        self.assertEqual(self.publish(0, 1, first=31)["status"], "review")
        self.now += HOUR/4
        self.assertTrue(ingest.tick(seat, now=self.now))
        self.assertEqual(self.describe()["status"], "review")
        self.assertEqual(watch.read(seat)["version"], version)
        self.assertEqual(self.change("pause")["due"], None)
        self.assertFalse(ingest.tick(seat, now=self.now + DAY))

    def test_enabling_at_five_does_not_move_noon_read_or_create_early_stale_notice(self):
        seat = self.owner_seat
        self.now += 12*HOUR
        daily = POLICY | dict(interval=1440)
        watch.change(seat, watch.read(seat)["version"], "save", daily, now=self.now)
        self.assertTrue(ingest.tick(seat, now=self.now))
        self.now += 5*HOUR
        state = watch.change(seat, watch.read(seat)["version"], "save",
                             daily | dict(export_time="06:00"), now=self.now)
        self.assertEqual(state["policy"]["regular_read"], "12:00")
        self.assertTrue(ingest.tick(seat, now=self.now))
        self.now += 13*HOUR
        self.path.write_text("date,scope,unit,amount\n2028-02-28,Trial,USD,30\n2028-02-29,Trial,USD,80\n")
        self.assertTrue(ingest.tick(seat, now=self.now))
        self.assertTrue(ingest.tick(seat, now=self.now+6*HOUR))
        self.assertTrue(watch.tick(seat, now=self.now+6*HOUR))
        self.now += DAY
        self.assertTrue(ingest.tick(seat, now=self.now))
        self.assertFalse(watch.tick(seat, now=self.now))
        self.assertEqual(watch.read(seat)["result"]["status"], "missing")
        self.assertEqual(ingest.read(seat, now=self.now)["due"], self.now+6*HOUR)

    def test_timed_pickup_preserves_correction_hold_and_duplicate_guard(self):
        seat = self.owner_seat
        self.now += 12*HOUR
        watch.change(seat, watch.read(seat)["version"], "save",
                     POLICY | dict(interval=1440, export_time="06:00"), now=self.now)
        self.assertTrue(ingest.tick(seat, now=self.now))
        self.now += 18*HOUR
        file = "date,scope,unit,amount\n2028-02-28,Trial,USD,30\n2028-02-29,Trial,USD,80\n"
        self.path.write_text(file)
        self.assertFalse(ingest.tick(seat, now=self.now-HOUR/60))
        self.assertTrue(ingest.tick(seat, now=self.now))
        self.assertTrue(self.describe()["current"])
        version = watch.read(seat)["version"]
        self.now += 6*HOUR
        self.assertTrue(ingest.tick(seat, now=self.now))
        self.assertEqual(watch.read(seat)["version"], version)
        self.path.write_text(file.replace("USD,30", "USD,31"))
        self.now += 18*HOUR
        self.assertTrue(ingest.tick(seat, now=self.now))
        self.assertEqual(ingest.read(seat, now=self.now)["status"], "review")
        self.assertEqual(watch.read(seat)["version"], version)

    def test_partial_day_utc_leap_backfill_and_changed_contract(self):
        self.now = (START+DAY-HOUR).astimezone(timezone(8*HOUR))
        self.assertEqual(self.publish(0)["status"], "held")
        self.now = (START+DAY).astimezone(timezone(-8*HOUR))
        self.assertEqual(self.publish(0)["status"], "accepted")
        self.now = START+3*DAY
        for indices in ((0, 2), (0, 2, 1), (0, 1, 2, 3)):
            self.assertEqual(self.publish(*indices)["status"], "held")
            self.assertEqual(self.describe()["cutoff"], "2028-02-28")
        self.assertEqual(self.publish(0, 1, 2)["status"], "accepted")
        state = watch.read(self.owner_seat)
        with self.assertRaises(ValueError):
            watch.change(self.owner_seat, state["version"], "save", POLICY | dict(scope="New"), now=self.now)
        revised = watch.change(self.owner_seat, state["version"], "save", POLICY | dict(limit="160"), now=self.now)
        self.assertEqual(revised["result"]["status"], "over")
        self.assertEqual(revised["provenance"], state["provenance"])

    def test_read_outage_capped_backoff_and_recovery(self):
        self.publish(0)
        self.now += HOUR
        with patch.object(ingest, "_load", side_effect=PermissionError("private")):
            for minutes in [1, 2, 4, 8, 16, 32, 60, 60]:
                watch.tick(self.owner_seat, now=self.now)
                self.assertTrue(ingest.tick(self.owner_seat, now=self.now))
                source = ingest.read(self.owner_seat, now=self.now)
                self.assertEqual(self.describe()["status"], "retry")
                self.assertNotIn("private", source["warning"])
                self.assertEqual(source["due"], self.now+timedelta(minutes=minutes))
                self.now = source["due"]
        watch.tick(self.owner_seat, now=self.now)
        self.assertTrue(ingest.tick(self.owner_seat, now=self.now))
        self.assertTrue(self.describe()["current"])


class DeliveryReplay(TestCase):
    def test_release_precedes_warning_and_day_close_precedes_release(self):
        from evaluation.freshness78.replay import DELAYS, replay
        for delay in DELAYS:
            for tolerance in (0, 2):
                run = replay("step", delay, tolerance)
                self.assertEqual(run["actual_excess_usd"], 540)
                self.assertEqual(str(run["crossing_day"]), "2028-03-06")
                self.assertEqual(run["timely"], delay < (1+tolerance)*24)
                warning = run["warning"]
                if warning:
                    close = datetime.fromisoformat(warning["cutoff"]).replace(tzinfo=timezone.utc)+DAY
                    self.assertEqual(warning["available"], close+delay*HOUR)
                    sequence = [warning[k] for k in ("available", "read", "accepted", "evaluated")]
                    self.assertEqual(sequence, sorted(sequence))
                    self.assertLessEqual(run["first_projection"], warning["evaluated"])
                    self.assertLessEqual(warning["lag"], tolerance)
                    self.assertGreaterEqual(warning["coverage_age_hours"], delay)
        self.assertEqual(replay("step", 0), replay("step", 0))

    def test_unobservable_shock_gaps_and_late_correction(self):
        from evaluation.freshness78.replay import replay
        shock = replay("shock", 0)
        self.assertIsNone(shock["first_projection"])
        self.assertEqual(shock["actual_excess_usd"], 200)
        self.assertIsNone(replay("step", "gap")["first_observed_over"])
        self.assertGreater(replay("step", "reordered")["polls"]["held"], 0)
        correction = replay("step", "correction")
        self.assertFalse(correction["timely"])
        self.assertEqual(correction["polls"]["corrected"], 1)
        self.assertEqual(correction["first_observed_over"], replay("step", "backfill")["first_observed_over"]+2*HOUR)


class Exceptions(TestCase):
    def test_pause_and_repeated_holds_do_not_report_recovery(self):
        events = []
        for i, status in enumerate(("accepted", "duplicate", "retry", "held", "paused", "waiting",
                                    "held", "review", "duplicate", "duplicate", "retry")):
            events.insert(0, dict(status=status, at=i, detail=status, through="2028-02-29", revision=5))
        recent, resolved = freshness.file_exceptions(events)
        self.assertEqual(recent, dict(status="retry", first_seen=10, detail="retry"))
        self.assertEqual(resolved, dict(first_seen=2, status="review", detail="review",
                                        resolved=8, revision=5, through="2028-02-29"))
        self.assertEqual(freshness.file_exceptions(events[1:3]), [])
