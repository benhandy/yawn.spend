"""Explicit synthetic rehearsal via python -m enterprise test enterprise.capacity."""
from concurrent.futures import ThreadPoolExecutor
from math import ceil
from threading import Barrier
from time import monotonic, sleep

from django.conf import settings
from django.db import connections

from . import jobs, ops
from .test_ops import Rehearsal
from .test_parser import dense_csv


class Capacity(Rehearsal):
    def test_ten_submissions(self):
        # Ten pre-authenticated sessions, four tenants (3, 3, 2, 2). Time the
        # POST including authorization through first observed HTML outcome.
        owners = [self.owner(f"studio{i}") for i in range(4)]
        sessions = [self.signed_in(owners[i % 4]) for i in range(10)]
        tokens = [client.get("/").context["token"] for client in sessions]
        disputed = (settings.ROOT / "examples/pilot/disputed.csv").read_bytes()
        payloads = [dense_csv(i) if i < 8 else disputed for i in range(10)]
        start = Barrier(10, timeout=30)

        def upload(index):
            try:
                start.wait()
                began = monotonic()
                result = self.submit(sessions[index], tokens[index], payloads[index])
                self.assertEqual(result.status_code, 302)
                return began, result.url
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=10) as pool:
            submissions = list(pool.map(upload, range(10)))

        # One worker, including a full idle polling interval for a conservative run.
        sleep(0.5)
        pending = set(range(10))
        elapsed = []
        while pending:
            self.assertTrue(jobs.work_once())
            for index in sorted(pending):
                began, url = submissions[index]
                response = sessions[index].get(url)
                if response.has_header("X-Import-State"):
                    continue
                elapsed.append(round((monotonic() - began) * 1000))
                self.assertEqual(response.status_code, 200)
                if index < 8:
                    self.assertContains(response, "561.728394506")
                else:
                    self.assertContains(response, "disagrees")
                pending.remove(index)
        counts = ops.summary(settings.OPS_PATH)
        for stage, n in (("held", 2), ("ready", 8), ("queue_delay", 10)):
            self.assertEqual(counts[stage]["count"], n)
        p95 = sorted(elapsed)[ceil(len(elapsed)*0.95)-1]
        print(f"10 concurrent submissions, observed ms {sorted(elapsed)}, p95 {p95} ms, "
              f"15 s rehearsal target {'met' if p95 <= 15000 else 'missed'}")
        print("Counters", counts)

    def test_saturation_then_retry(self):
        owner = self.owner("Full queue")
        client = self.signed_in(owner)
        for i in range(3):
            jobs.enqueue(owner, 0, dense_csv(i), "csv")
        token = client.get("/").context["token"]
        full = self.submit(client, token, dense_csv(3))
        self.assertContains(full, "Three imports are open", status_code=422)
        jobs.cancel(owner, jobs.recent(owner)[0].pk)
        retry = self.submit(client, token, dense_csv(3))
        self.assertEqual(retry.status_code, 302)
        for _ in range(3):
            self.assertTrue(jobs.work_once())
        self.assertContains(client.get(retry.url), "561.728394506")
        self.assertEqual(ops.summary(settings.OPS_PATH)["preview_rejected"]["count"], 1)
