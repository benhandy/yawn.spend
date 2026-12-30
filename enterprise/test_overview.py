import json
from datetime import date
from unittest.mock import patch

from django.test import override_settings

from . import overview
from .test_ops import Rehearsal


class Overview(Rehearsal):
    def test_cannot_serve_without_the_database(self):
        self.owner("private-workspace")
        with patch.object(overview.connection, "cursor", side_effect=RuntimeError("sensitive detail")), \
                patch.object(overview, "probe", return_value=False):
            sample = overview.collect(8771)
        self.assertEqual(sample["verdict"], "stop")
        self.assertFalse(sample["checks"]["database"])
        self.assertEqual(sample["actions"][0]["code"], "database")
        self.assertIsNone(sample["operations"]["imports"])
        for word in ("private-workspace", "sensitive detail", "127.0.0.1", "reader_writer"):
            self.assertNotIn(word, json.dumps(sample))

    @override_settings(MANAGED_IDENTITY=True)
    def test_gated_identity_and_no_recovery_by_file_age(self):
        with patch("enterprise.managed.available", return_value=False), \
                patch.object(overview.readiness, "diagnose", return_value=dict(
                    runtime_role=True, row_policies=True, migrations=True, worker=True,
                    imports_enabled=True, deletion_ledger=True)), \
                patch.object(overview, "probe", return_value=True):
            sample = overview.collect(8771)
        self.assertEqual(sample["identity"], "fixture_unavailable")
        self.assertEqual(sample["actions"][0]["code"], "identity")
        self.assertEqual(sample["verdict"], "stop")
        self.assertEqual(sample["recovery"]["status"], "unverified")

    def test_version_window_and_number_of_actions(self):
        self.assertGreater(overview.database(date(2026, 12, 30))["size_mib"], 0)
        checks = dict(runtime_role=True, row_policies=True, migrations=True, worker=True,
                      imports_enabled=True, deletion_ledger=True, database=True, web_ready=True, web_live=True)
        self.assertEqual(overview.actions(checks, "local_accounts", {"support": "listed"}, []), [])
        actions = overview.actions(checks, "local_accounts", {"support": "ended"},
                                   ["inspect_import_backlog", "untrusted detail"])
        self.assertEqual([a["code"] for a in actions], ["support_ended", "inspect_import_backlog"])
        self.assertNotIn("untrusted detail", json.dumps(actions))
        checks.update(worker=False, web_ready=False, imports_enabled=False)
        self.assertEqual([a["severity"] for a in overview.actions(
            checks, "local_accounts", {"support": "listed"}, ["server_error"])], ["stop", "review", "review"])

    def test_probe_refusals_are_visible_without_counting_poll_traffic(self):
        from django.conf import settings
        from django.http import HttpResponse
        from django.test import RequestFactory
        from . import ops

        request = RequestFactory().get("/health/ready/")
        ops.measure(lambda _: HttpResponse(status=503))(request)
        ops.measure(lambda _: HttpResponse(status=200))(request)
        self.assertEqual(ops.alerts(settings.OPS_PATH), ["health_refusal"])
        self.assertEqual(set(ops.summary(settings.OPS_PATH)), {"health_refusal"})

    def test_web_refuses_redirect_and_malformed_reply(self):
        with patch.object(overview, "HTTPConnection") as factory:
            response = factory.return_value.getresponse.return_value
            response.status = 302
            self.assertFalse(overview.probe(8771, "ready"))
            response.status = 200
            response.read.return_value = b"untrusted"
            self.assertFalse(overview.probe(8771, "ready"))
            response.read.return_value = b'{"status": "ready"}'
            self.assertTrue(overview.probe(8771, "ready"))
            self.assertEqual(factory.return_value.close.call_count, 3)

    def test_offline_report_limits_disclosure_and_rejects_wrong_state(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from . import operator_report
        with TemporaryDirectory() as temp, patch.object(overview, "probe", return_value=False):
            path = Path(temp)/"overview.json"
            sample = dict(overview.collect(8771), event="operator_overview", hosting_enabled=False,
                          extra="irrelevant user data")
            path.write_text(json.dumps(sample))
            html = operator_report.render([path])
            self.assertIn("Keep traffic offline", html)
            self.assertNotIn("irrelevant user data", html)
            sample["verdict"] = "clear"
            path.write_text(json.dumps(sample))
            with self.assertRaises(ValueError):
                operator_report.render([path])
            sample["verdict"] = "stop"
            sample["actions"][0]["instruction"] = "Unexpected"
            path.write_text(json.dumps(sample))
            with self.assertRaises(ValueError):
                operator_report.render([path])
            path.write_text('{"event":1,"event":2}')
            with self.assertRaises(ValueError):
                operator_report.render([path])

    def test_future_timestamps_show_a_warning_and_missing_signals_are_held(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from . import operator_report
        with TemporaryDirectory() as temp, patch.object(overview, "probe", return_value=True):
            path = Path(temp)/"reading.json"
            sample = dict(overview.collect(8771), event="operator_overview", hosting_enabled=False)
            ops = sample["operations"]
            ops["local_storage"].update(archive_file_age_seconds=-1, checkpoint_file_age_seconds=0, free_mib=3000)
            ops["signals"] = ["check_snapshot_and_checkpoint"]
            sample["actions"] = overview.actions(sample["checks"], sample["identity"], sample["database"], ops["signals"])
            sample["verdict"] = sample["actions"][0]["severity"]
            path.write_text(json.dumps(sample))
            self.assertIn("Future timestamp", operator_report.render([path]))
            ops["local_storage"]["free_mib"] = 0
            path.write_text(json.dumps(sample))
            with self.assertRaises(ValueError):
                operator_report.render([path])
            ops["local_storage"]["free_mib"] = 2000
            ops["imports"] = dict(oldest_incomplete_seconds=61)
            path.write_text(json.dumps(sample))
            with self.assertRaises(ValueError):
                operator_report.render([path])
