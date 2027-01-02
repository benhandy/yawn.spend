"""Compare representative simulation traces with persisted notices and issue dates."""
from datetime import datetime, time, timedelta, timezone

from evaluation.reliability88.replay import START, schedule, simulate, streams, terms
from . import watch
from .test_ops import Rehearsal


class WarningParity(Rehearsal):
    def test_daily_and_corrected_releases(self):
        # Cover each delivery schedule with a different history. Exercise actual
        # workspace locks, correction confirmation, scheduled holds and closure.
        sample = {"clean": "early-02", "delayed": "seasonal-03", "corrected": "flat-01",
                  "combined": "gradual-07", "outages": "abrupt-05", "outages_corrected": "late-08"}
        tested = set()
        for r in streams():
            mode = r["mode"]
            if sample[mode] != r["id"]:
                continue
            with self.subTest(mode=mode):
                seat = self.owner(mode)
                policy = terms(r["limit"], 7 if "corrected" in mode else 3)
                events = simulate(policy, r["releases"])
                version = 0
                dates = []
                for (day, rows, delivery), expected in zip(schedule(r["releases"]), events, strict=True):
                    now = datetime.combine(START + timedelta(days=day), time(), tzinfo=timezone.utc)
                    if day == 0:
                        state = watch.change(seat, version, "save", policy, now=now)
                    elif delivery:
                        state = watch.change(seat, version, "import", dict(rows=rows, corrected=True), now=now)
                    else:
                        self.assertTrue(watch.tick(seat, now=now))
                        state = watch.read(seat, history_limit=1)
                    notice = state["notice"] if state["version"] != version else ""
                    status = state["result"]["status"]
                    self.assertEqual((day, status, notice), expected[:3])
                    if notice and status == "projected":
                        dates.append(now.date())
                    version = state["version"]
                record = watch.read(seat, include_issued=True)["issued"]
                self.assertEqual(bool(record and record["notice"]), bool(dates))
                if dates:
                    self.assertEqual(record["notice"]["at"].date(), dates[0])
                tested.add(mode)
        self.assertEqual(tested, set(sample))
