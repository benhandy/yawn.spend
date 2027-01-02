"""Opt-in integration benchmark on a disposable PostgreSQL test database."""
from decimal import Decimal
from hashlib import sha256
import json
import os
import resource
import sys
from time import perf_counter

from django.db import connection, transaction

from enterprise.test_full import URL, post
from enterprise.test_ops import Rehearsal
from evaluation.files97.verify import pack
from pilot import store
from . import corpus, reference


class Scale(Rehearsal):
    def test_monthly(self):
        self.assertEqual(connection.vendor, "postgresql")
        for size in map(int, os.environ.get("FINANCE_SCALE", "10000").split(",")):
            self.assertTrue(100 <= size <= 1_000_000)
            with self.subTest(size=size):
                self.measure(size)

    def measure(self, size):
        report = {"rows": size}
        def timed(label, operation):
            start = perf_counter()
            result = operation()
            report[label + "_ms"] = round((perf_counter()-start)*1000, 2)
            return result

        raw = timed("generate", lambda: corpus.azure("Mosaic", 4, size))
        money, count, samples = timed("reference", lambda: reference.totals(raw))
        self.assertEqual(count, size)
        cents = int(money["total"] * 100)
        control = corpus.azure_invoice("Mosaic", 4, cents+60_000)
        data = pack({"actual-cost.csv.gz": raw, "invoice.json": control})
        seat = self.owner("QA" + str(size))
        client = self.signed_in(seat)
        start = client.get(URL)
        page = timed("preview", lambda: post(client, start, "preview", data))
        self.assertEqual(page.status_code, 200, page.context and page.context.get("error"))
        saved = timed("save", lambda: post(client, page, "save", data, confirm="yes"))
        self.assertEqual(saved.status_code, 302, saved.context and saved.context.get("error"))
        current = timed("open", lambda: client.get(saved.url))
        item = current.context["selected"]
        summary = item.summary
        self.assertEqual(summary["count"], size)
        self.assertEqual(summary["sources"][0]["digest"], sha256(raw).hexdigest())
        self.assertEqual(item.invoice["digest"], sha256(control).hexdigest())
        for bucket, value in money.items():
            self.assertEqual(Decimal(summary[bucket]), value)
        self.assertEqual(current.context["difference"], "600")
        with transaction.atomic(), connection.cursor() as db:
            store._workspace(seat)
            db.execute("SELECT pg_column_size(pages), pg_column_size(summary), jsonb_array_length(pages) "
                       "FROM enterprise_costreview WHERE id = %s AND workspace_id = %s", [item.pk, seat.workspace_id])
            pages, header, blocks = db.fetchone()
        report.update(pages_bytes=pages, summary_bytes=header, blocks=blocks,
                      expanded_bytes=summary["sources"][0]["expanded"], upload_bytes=len(data),
                      source_sha256=summary["sources"][0]["digest"], total=summary["total"], ai=summary["ai"])
        for key, number in [("first", 2), ("last", count+1)]:
            response = timed("query_"+key, lambda: client.get(saved.url+f"&rows={number}"))
            self.assertEqual(response.context["requested"], number)
            line = next(line for line in response.context["lines"] if line[0] == number)
            self.assertEqual((line[4], Decimal(line[5])), samples[number])
            self.assertIn("CSV row " + str(number), line[6])
            self.assertContains(response, f'id="row-{number}"')
        # The direct link must never truncate an unsupported row number.
        self.assertNotIn("requested", client.get(saved.url+"&rows=10000010").context)
        issued = timed("issue", lambda: post(client, current, "issue"))
        self.assertEqual(issued.status_code, 302)
        document = timed("download", lambda: client.get(issued.url + "?download=1"))
        self.assertContains(document, "Pretax less report 600 USD")
        self.assertContains(document, "Unexplained before tax · +600 USD")
        self.assertContains(document, summary["sources"][0]["digest"])
        self.assertContains(document, item.invoice["digest"])
        # Child high-water mark, including any earlier smaller sizes in this process.
        divisor = 2**20 if sys.platform == "darwin" else 1024
        for name, who in [("children", resource.RUSAGE_CHILDREN), ("app", resource.RUSAGE_SELF)]:
            report[name + "_peak_mib"] = round(resource.getrusage(who).ru_maxrss/divisor, 1)
        print("MEASURE " + json.dumps(report, sort_keys=True), flush=True)
