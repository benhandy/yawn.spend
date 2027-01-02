from django.conf import settings

from pilot import finance, store
from . import duration, jobs
from .test_ops import Rehearsal


class Rates(Rehearsal):
    def test_confirmed_nonpersistent(self):
        owner = self.owner("Summit")
        client = self.signed_in(owner)
        folder = settings.ROOT / "evaluation/returning"
        data = finance.parse((folder / "third.csv").read_bytes(), "csv")
        store.save(owner, 0, data)
        job = jobs.enqueue(owner, 1, (folder / "longer.csv").read_bytes(), "csv")
        jobs.work_once()
        page = f"/imports/{job.pk}/"
        url = page + "duration/"
        self.assertContains(client.get(page), url)
        self.assertNotContains(client.get(url), "22.333333")
        self.assertEqual(client.post(url).status_code, 422)
        checked = client.post(url, {"scope": "yes"})
        for label in ("22.333333", "20.00 per day", "lower", "+13.00"):
            self.assertContains(checked, label)
        self.assertEqual(self.signed_in(self.owner("Other")).get(url).status_code, 409)
        with self.assertRaises(store.Conflict):
            jobs.accept(owner, job.pk)
        self.assertEqual(len(store.history(owner)), 1)
        store.erase(owner, 1)
        self.assertEqual(client.get(url).status_code, 409)

    def test_incompatible_days_never_offer_a_combination(self):
        owner = self.owner("Separate")
        def csv(day, currency):
            return ("date,provider,amount,currency\n" +
                    "".join(f"2025-06-0{i},Cedar,1,{currency}\n" for i in day)).encode()
        store.save(owner, 0, finance.parse(csv([1, 2], "USD"), "csv"))
        for dates, unit in [([2], "USD"), ([3], "EUR"), ([3, 5], "USD")]:
            job = jobs.enqueue(owner, 1, csv(dates, unit), "csv")
            jobs.work_once()
            self.assertEqual(jobs.lookup(owner, job.pk).state, "held")
            self.assertIsNone(jobs.lookup(owner, job.pk).source_choice)

    def test_direction_below_display_precision(self):
        a, b = [duration.measure(dict(total=t, rows=[dict(date="2025-04-01")]))
                for t in ("1.000000000001", "1.000000000002")]
        self.assertEqual(a["rate"], b["rate"])
        self.assertEqual(duration.compare(a, b)["direction"], "higher")
