"""Strict managed identity requires a fresh dual-method assertion, even on step-up."""
import json
from pathlib import Path
import tempfile
from unittest.mock import patch

from django.http import QueryDict
from django.test import SimpleTestCase, override_settings

from . import stage_factors


class Factors(SimpleTestCase):
    def test_require_dedicated_environment(self):
        for env in ({"YAWN_FACTOR_CHECK": "required"}, {"YAWN_FACTOR_CHECK": "maybe"}):
            with patch.dict("os.environ", env, clear=True), self.assertRaises(ValueError):
                stage_factors.required()

    def test_per_subject_counters_one_use_and_throttle(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "prover.json"
            check = stage_factors.Challenges(["first", "second"], path)
            self.assertFalse(path.stat().st_mode & 0o077)
            fields = json.loads(path.read_text())["first"]
            request = QueryDict(mutable=True)
            request.update(passphrase=fields["passphrase"], number=fields["codes"][0])
            self.assertFalse(check.accept("second", request))
            self.assertTrue(check.accept("first", request))
            self.assertFalse(check.accept("first", request))
            request["number"] = fields["codes"][1]
            doubled = request.copy()
            doubled.appendlist("number", fields["codes"][1])
            for _ in range(4):
                self.assertFalse(check.accept("first", doubled))
            self.assertFalse(check.accept("first", request))
            with patch.object(stage_factors.time, "monotonic", return_value=10**18):
                self.assertTrue(check.accept("first", request))
